"""Backtest comparativo Breakout GOLD — baseline vs variante gerenciada.

  ./run.sh breakout_bot/backtest_comparative.py --baseline gold_locked --variant gold_breakout_managed
  ./run.sh breakout_bot/backtest_comparative.py --from 01.01.2024 --to 25.06.2026
  ./run.sh breakout_bot/backtest_comparative.py --baseline gold_locked --variant gold_locked_be --split-wfa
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

from breakout_bot import config
from breakout_bot.engine import BreakoutEngine
from breakout_bot.profiles import apply, load
from breakout_bot.profiles import core as breakout_core
from mt5_connect import connect_mt5
from portfolio.validate_runner import validate_tester, validate_walk_forward

DEFAULT_START = "01.01.2024"
DEFAULT_END = "25.06.2026 23:59"
SYMBOL = "GOLD"

WFA_IS = ("01.01.2025", "31.12.2025 23:59", 365)
WFA_OOS = ("01.01.2026", "01.06.2026 00:00", 151)

@dataclass
class RunResult:
    profile: str
    net: float
    trades: int
    win_rate: float
    dd_pct: float
    pf: float
    mc_dd_95: float
    mc_worst: float


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Breakout GOLD comparative backtest")
    p.add_argument("--baseline", default="gold_locked")
    p.add_argument("--variant", default="gold_breakout_managed")
    p.add_argument("--from", dest="start_date", default=DEFAULT_START)
    p.add_argument("--to", dest="end_date", default=DEFAULT_END)
    p.add_argument("--quiet", action="store_true")
    p.add_argument(
        "--split-wfa",
        action="store_true",
        help="Split IS 2025 / OOS 2026 com WFE para baseline e variante",
    )
    return p.parse_args()


def _tester_cfg(bot_name: str, start: str, end: str) -> dict:
    return {
        "bot_name": bot_name,
        "symbols": [SYMBOL],
        "timeframe": "H1",
        "start_date": start,
        "end_date": end,
        "modelling": breakout_core.BACKTEST_RANGE["modelling"],
        "leverage": breakout_core.BACKTEST_RANGE["leverage"],
        "deposit": breakout_core.BACKTEST_RANGE["deposit"],
    }


def _run(profile_name: str, start: str, end: str, *, quiet: bool) -> tuple[RunResult, dict]:
    from strategytester5.tester import StrategyTester

    apply(load(profile_name))
    bot_name = f"Breakout H1 GOLD [{profile_name}]"

    connect_mt5()
    tester = StrategyTester(
        tester_config=_tester_cfg(bot_name, start, end),
        mt5_instance=mt5,
        logging_level=logging.WARNING if quiet else logging.INFO,
    )
    engine = BreakoutEngine(tester.simulated_mt5, symbols=[SYMBOL])

    if not quiet:
        exit_flag = getattr(config, "USE_EXIT_MANAGER", False)
        be_ratio = getattr(config, "BE_RATIO", 1.0)
        print(
            f"\n=== {profile_name} | {start} -> {end} | "
            f"W={config.WINDOW} S={config.SHIFT} RR={config.RR_RATIO} "
            f"vol={config.USE_VOLUME_FILTER} exit={exit_flag} be={be_ratio} ===\n"
        )

    tester.run(engine.tick)
    s = tester.report_stats
    wr = (100.0 * s.profit_trades / s.total_trades) if s.total_trades else 0.0

    slug = f"breakout_gold_{profile_name}_{start.replace('.', '')}"
    validation = validate_tester(tester, slug, print_report=not quiet)
    mc = validation.get("mc") or {}

    row = RunResult(
        profile=profile_name,
        net=s.net_profit,
        trades=s.total_trades,
        win_rate=wr,
        dd_pct=s.balance_drawdown_relative,
        pf=float(s.profit_factor or 0),
        mc_dd_95=abs(mc.get("mc_expected_drawdown_95ci", 0)) * 100,
        mc_worst=abs(mc.get("mc_worst_case_simulated", 0)) * 100,
    )
    mt5.shutdown()
    return row, validation


def _print_row(r: RunResult) -> None:
    print(
        f"{r.profile:<24} {r.net:>+10.2f} {r.trades:>7} {r.win_rate:>5.1f}% "
        f"{r.pf:>6.2f} {r.dd_pct:>5.2f}% {r.mc_dd_95:>6.2f}% {r.mc_worst:>6.2f}%"
    )


def _print_comparison(baseline: RunResult, variant: RunResult, *, label: str) -> None:
    header = (
        f"{'Perfil':<24} {'Net $':>10} {'Trades':>7} {'WR%':>6} "
        f"{'PF':>6} {'DD%':>6} {'MC95%':>7} {'MCworst':>7}"
    )
    print(f"\n=== {label} ===")
    print(header)
    print("-" * len(header))
    _print_row(baseline)
    _print_row(variant)
    print("-" * len(header))

    delta_net = variant.net - baseline.net
    delta_dd = variant.dd_pct - baseline.dd_pct
    delta_mc = variant.mc_dd_95 - baseline.mc_dd_95
    print(
        f"Delta ({variant.profile} - {baseline.profile}): "
        f"net {delta_net:+.2f} | DD {delta_dd:+.2f}pp | MC95 {delta_mc:+.2f}pp"
    )


def _run_wfa_split(args: argparse.Namespace) -> None:
    is_start, is_end, is_days = WFA_IS
    oos_start, oos_end, oos_days = WFA_OOS
    deposit = float(breakout_core.BACKTEST_RANGE["deposit"])

    print("=== BREAKOUT WFA SPLIT IS/OOS ===")
    print(f"IS:  {is_start} -> {is_end} ({is_days}d)")
    print(f"OOS: {oos_start} -> {oos_end} ({oos_days}d)")
    print(f"Baseline: {args.baseline} | Variante: {args.variant} | GOLD H1 | risco 1% $10k")

    profiles = (args.baseline, args.variant)
    is_rows: dict[str, RunResult] = {}
    oos_rows: dict[str, RunResult] = {}
    is_vals: dict[str, dict] = {}
    oos_vals: dict[str, dict] = {}

    for name in profiles:
        print(f"\n[{name}] IS 2025...", flush=True)
        is_rows[name], is_vals[name] = _run(name, is_start, is_end, quiet=True)
        print(f"[{name}] OOS 2026...", flush=True)
        oos_rows[name], oos_vals[name] = _run(name, oos_start, oos_end, quiet=True)

    _print_comparison(is_rows[args.baseline], is_rows[args.variant], label="IN-SAMPLE 2025")
    _print_comparison(oos_rows[args.baseline], oos_rows[args.variant], label="OUT-OF-SAMPLE 2026")

    print("\n=== WALK-FORWARD EFFICIENCY ===")
    wfe_results: dict[str, dict] = {}
    for name in profiles:
        print(f"\n--- {name} ---")
        wfe = validate_walk_forward(
            is_vals[name],
            oos_vals[name],
            is_days=is_days,
            oos_days=oos_days,
            deposit=deposit,
        )
        wfe_results[name] = wfe

    base_wfe = wfe_results[args.baseline]["wfe_pct"]
    var_wfe = wfe_results[args.variant]["wfe_pct"]
    print(f"\nResumo WFE:")
    print(f"  {args.baseline:<24} WFE {base_wfe:.1f}%")
    print(f"  {args.variant:<24} WFE {var_wfe:.1f}%  (meta >= 70%)")

    var_ok = wfe_results[args.variant].get("aprovada")
    if var_ok is True:
        print(f"\n=> [APROVADO] {args.variant} WFE >= 70% no OOS 2026.")
    elif var_ok is None:
        print(f"\n=> [INCONCLUSIVO] OOS 2026 com poucos trades para WFE confiavel.")
    else:
        print(f"\n=> [REPROVADO] {args.variant} WFE abaixo de 70% — validar antes do forward test.")


def main() -> None:
    args = _parse_args()

    if args.split_wfa:
        _run_wfa_split(args)
        return

    print("=== BREAKOUT COMPARATIVO ===")
    print(f"Periodo: {args.start_date} -> {args.end_date} | GOLD H1 | risco 1% $10k\n")

    baseline, _ = _run(args.baseline, args.start_date, args.end_date, quiet=True)
    variant, _ = _run(args.variant, args.start_date, args.end_date, quiet=True)

    _print_comparison(baseline, variant, label="PERIODO COMPLETO")

    if variant.trades != baseline.trades:
        print(
            f"\n[AVISO] Contagem de trades difere ({baseline.trades} vs {variant.trades}). "
            "Filtros de entrada distintos — comparacao mistura edge de entrada com gestao de saida."
        )
    elif delta_net >= 0 and delta_dd <= 0:
        print("\n=> Variante melhora ou mantem retorno com DD igual/menor.")
    elif delta_dd < baseline.dd_pct:
        print("\n=> Variante reduz drawdown, mas verifique se o net compensa.")
    else:
        print("\n=> Variante nao melhora perfil risco/retorno neste periodo.")


if __name__ == "__main__":
    main()
