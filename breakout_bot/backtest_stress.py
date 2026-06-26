"""Stress test Breakout GOLD — breakdown anual 2022-2026.

  ./run.sh breakout_bot/backtest_stress.py --profile gold_locked --yearly --quiet
  ./run.sh breakout_bot/backtest_stress.py --profile gold_locked --from 01.01.2024 --to 25.06.2026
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

DEFAULT_START = "01.06.2022"
DEFAULT_END = "25.06.2026 23:59"
SYMBOL = "GOLD"

YEAR_PERIODS = (
    ("2022", "01.06.2022", "31.12.2022 23:59"),
    ("2023", "01.01.2023", "31.12.2023 23:59"),
    ("2024", "01.01.2024", "31.12.2024 23:59"),
    ("2025", "01.01.2025", "31.12.2025 23:59"),
    ("2026", "01.01.2026", "25.06.2026 23:59"),
)


@dataclass
class RunResult:
    net: float
    trades: int
    win_rate: float
    dd_pct: float
    pf: float
    year: str = ""


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Breakout GOLD stress test")
    p.add_argument("--from", dest="start_date", default=DEFAULT_START)
    p.add_argument("--to", dest="end_date", default=DEFAULT_END)
    p.add_argument("--yearly", action="store_true")
    p.add_argument("--quiet", action="store_true")
    p.add_argument("--profile", default="gold_locked")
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


def _run(start: str, end: str, *, profile_name: str, quiet: bool, year: str = "") -> RunResult:
    from strategytester5.tester import StrategyTester

    apply(load(profile_name))
    suffix = f" Y{year}" if year else ""
    bot_name = f"Breakout H1 GOLD [{profile_name}{suffix}]"

    connect_mt5()
    tester = StrategyTester(
        tester_config=_tester_cfg(bot_name, start, end),
        mt5_instance=mt5,
        logging_level=logging.WARNING if quiet else logging.INFO,
    )
    engine = BreakoutEngine(tester.simulated_mt5, symbols=[SYMBOL])

    if not quiet:
        print(
            f"\n=== Breakout {profile_name} | {start} -> {end} | "
            f"W={config.WINDOW} S={config.SHIFT} RR={config.RR_RATIO} "
            f"vol={config.USE_VOLUME_FILTER} spike={getattr(config, 'VOL_SPIKE_MIN', 1.0)} ===\n"
        )

    tester.run(engine.tick)
    s = tester.report_stats
    wr = (100.0 * s.profit_trades / s.total_trades) if s.total_trades else 0.0
    row = RunResult(
        net=s.net_profit,
        trades=s.total_trades,
        win_rate=wr,
        dd_pct=s.balance_drawdown_relative,
        pf=float(s.profit_factor or 0),
        year=year,
    )
    mt5.shutdown()
    return row


def main() -> None:
    args = _parse_args()
    apply(load(args.profile))

    print(f"=== BREAKOUT STRESS [{args.profile}] ===")
    print(
        f"GOLD H1 | W={config.WINDOW} S={config.SHIFT} RR={config.RR_RATIO} | "
        f"vol={config.USE_VOLUME_FILTER} spike={getattr(config, 'VOL_SPIKE_MIN', 1.0)} | "
        f"risco {config.RISK_PERCENT}% $10k\n"
    )

    if args.yearly:
        results: list[RunResult] = []
        for i, (year, start, end) in enumerate(YEAR_PERIODS, 1):
            print(f"[{i}/{len(YEAR_PERIODS)}] {year} ({start} -> {end})...", flush=True)
            results.append(_run(start, end, profile_name=args.profile, quiet=True, year=year))

        print("\n=== LUCRO LIQUIDO POR ANO ($) ===")
        print(f"{'Ano':<6} {'Lucro':>10} {'Trades':>7} {'WR%':>6} {'PF':>6} {'DD%':>6}")
        print("-" * 48)
        total_net = 0.0
        for r in results:
            total_net += r.net
            print(
                f"{r.year:<6} {r.net:>+10.0f} {r.trades:>7} {r.win_rate:>5.1f}% "
                f"{r.pf:>6.2f} {r.dd_pct:>5.2f}%"
            )
        print("-" * 48)
        print(f"{'SOMA':<6} {total_net:>+10.0f}  (contas reiniciadas $10k/ano)")
        print("\nNota: 2022=jun-dez | 2026=jan-jun. Soma anual != backtest continuo.")
        return

    r = _run(args.start_date, args.end_date, profile_name=args.profile, quiet=args.quiet)
    print(f"{'Periodo':<12} {'Lucro':>10} {'Trades':>7} {'WR%':>6} {'PF':>6} {'DD%':>6}")
    print("-" * 48)
    print(
        f"{args.start_date:<12} {r.net:>+10.2f} {r.trades:>7} {r.win_rate:>5.1f}% "
        f"{r.pf:>6.2f} {r.dd_pct:>5.2f}%"
    )


if __name__ == "__main__":
    main()
