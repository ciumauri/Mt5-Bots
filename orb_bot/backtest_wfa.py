"""Walk-Forward Analysis ORB — IS/OOS com WFE e Monte Carlo.

  ./run.sh orb_bot/backtest_wfa.py --profile us30_trend_h1
  ./run.sh orb_bot/backtest_wfa.py --profile us30_locked --is-year 2025 --oos-year 2026
"""

from __future__ import annotations

import argparse
import logging
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import MetaTrader5 as mt5

from mt5_connect import connect_mt5
from orb_bot import config
from orb_bot.engine import ORBEngine
from orb_bot.profiles import apply, load
from orb_bot.profiles import core
from portfolio.validate_runner import validate_tester, validate_walk_forward

SYMBOL = "US30Cash"

WFA_PERIODS = {
    2025: ("01.01.2025", "31.12.2025 23:59", 365),
    2026: ("01.01.2026", "01.06.2026 00:00", 151),
}


@dataclass
class RunResult:
    net: float
    trades: int
    win_rate: float
    dd_pct: float
    pf: float
    mc_dd_95: float
    mc_worst: float


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="ORB WFA IS/OOS")
    p.add_argument("--profile", default="us30_trend_h1")
    p.add_argument("--is-year", type=int, default=2025)
    p.add_argument("--oos-year", type=int, default=2026)
    p.add_argument("--quiet", action="store_true")
    return p.parse_args()


def _tester_cfg(bot_name: str, start: str, end: str) -> dict:
    return {
        "bot_name": bot_name,
        "symbols": [SYMBOL],
        "timeframe": "M15",
        "start_date": start,
        "end_date": end,
        "modelling": core.BACKTEST_RANGE["modelling"],
        "leverage": core.BACKTEST_RANGE["leverage"],
        "deposit": core.BACKTEST_RANGE["deposit"],
    }


def _run(profile_name: str, year: int, *, quiet: bool) -> tuple[RunResult, dict]:
    from strategytester5.tester import StrategyTester

    if year not in WFA_PERIODS:
        raise ValueError(f"Ano nao suportado: {year}. Use: {list(WFA_PERIODS)}")

    start, end, _ = WFA_PERIODS[year]
    apply(load(profile_name))
    bot_name = f"ORB M15 US30Cash [{profile_name} Y{year}]"

    connect_mt5()
    tester = StrategyTester(
        tester_config=_tester_cfg(bot_name, start, end),
        mt5_instance=mt5,
        logging_level=logging.WARNING if quiet else logging.INFO,
    )
    engine = ORBEngine(tester.simulated_mt5, symbols=[SYMBOL])

    if not quiet:
        print(
            f"\n=== {profile_name} Y{year} | {start} -> {end} | "
            f"R={config.RANGE_MINUTES}m RR={config.PAYOFF_RR} "
            f"trend={getattr(config, 'USE_MACRO_TREND_FILTER', False)} ===\n"
        )

    tester.run(engine.tick)
    s = tester.report_stats
    wr = (100.0 * s.profit_trades / s.total_trades) if s.total_trades else 0.0

    slug = f"orb_us30_{profile_name}_{year}"
    validation = validate_tester(tester, slug, print_report=not quiet)
    mc = validation.get("mc") or {}
    curve = validation.get("curve") or {}

    row = RunResult(
        net=s.net_profit,
        trades=s.total_trades,
        win_rate=wr,
        dd_pct=s.balance_drawdown_relative,
        pf=float(curve.get("fator_lucro_bruto") or s.profit_factor or 0),
        mc_dd_95=abs(mc.get("mc_expected_drawdown_95ci", 0)) * 100,
        mc_worst=abs(mc.get("mc_worst_case_simulated", 0)) * 100,
    )
    mt5.shutdown()
    return row, validation


def _print_row(label: str, r: RunResult) -> None:
    print(
        f"{label:<14} {r.net:>+10.2f} {r.trades:>7} {r.win_rate:>5.1f}% "
        f"{r.pf:>6.2f} {r.dd_pct:>5.2f}% {r.mc_dd_95:>6.2f}% {r.mc_worst:>6.2f}%"
    )


def main() -> None:
    args = _parse_args()
    is_year, oos_year = args.is_year, args.oos_year
    _, _, is_days = WFA_PERIODS[is_year]
    _, _, oos_days = WFA_PERIODS[oos_year]
    deposit = float(core.BACKTEST_RANGE["deposit"])

    apply(load(args.profile))
    print("=== ORB WFA SPLIT IS/OOS ===")
    print(
        f"Perfil: {args.profile} | magic 90005 | "
        f"R={config.RANGE_MINUTES}m {config.ENTRY_TYPE} RR={config.PAYOFF_RR} "
        f"vol={config.USE_VOLUME_FILTER} trend={getattr(config, 'USE_MACRO_TREND_FILTER', False)}"
    )
    print(f"IS:  {is_year} ({is_days}d) | OOS: {oos_year} ({oos_days}d) | risco 1% $10k\n")

    print(f"[{args.profile}] IS {is_year}...", flush=True)
    is_row, is_val = _run(args.profile, is_year, quiet=True)
    print(f"[{args.profile}] OOS {oos_year}...", flush=True)
    oos_row, oos_val = _run(args.profile, oos_year, quiet=True)

    header = (
        f"{'Janela':<14} {'Net $':>10} {'Trades':>7} {'WR%':>6} "
        f"{'PF':>6} {'DD%':>6} {'MC95%':>7} {'MCworst':>7}"
    )
    print(header)
    print("-" * len(header))
    _print_row(f"IS {is_year}", is_row)
    _print_row(f"OOS {oos_year}", oos_row)
    print("-" * len(header))

    print("\n=== WALK-FORWARD EFFICIENCY ===")
    wfe = validate_walk_forward(
        is_val,
        oos_val,
        is_days=is_days,
        oos_days=oos_days,
        deposit=deposit,
    )

    if wfe.get("aprovada") is True:
        print(f"\n=> [APROVADO] WFE {wfe['wfe_pct']:.1f}% >= 70%")
    elif wfe.get("aprovada") is None:
        print("\n=> [INCONCLUSIVO] OOS com poucos trades para WFE confiavel.")
    else:
        print(f"\n=> [REPROVADO] WFE {wfe['wfe_pct']:.1f}% abaixo de 70%.")


if __name__ == "__main__":
    main()
