"""Stress test ORB baseline — 4 anos + breakdown anual.

  ./run.sh orb_bot/backtest_stress.py
  ./run.sh orb_bot/backtest_stress.py --yearly --quiet

NAO altera us30_baseline.py; so datas no tester.
"""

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

DEFAULT_START = "01.06.2022"
DEFAULT_END = "01.06.2026 00:00"
SYMBOL = "US30Cash"

YEAR_PERIODS = (
    ("2022", "01.06.2022", "31.12.2022 23:59"),
    ("2023", "01.01.2023", "31.12.2023 23:59"),
    ("2024", "01.01.2024", "31.12.2024 23:59"),
    ("2025", "01.01.2025", "31.12.2025 23:59"),
    ("2026", "01.01.2026", "01.06.2026 00:00"),
)


@dataclass
class RunResult:
    net: float
    trades: int
    win_rate: float
    dd_pct: float
    year: str = ""
    report: str = ""


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="ORB baseline stress test")
    p.add_argument("--from", dest="start_date", default=DEFAULT_START)
    p.add_argument("--to", dest="end_date", default=DEFAULT_END)
    p.add_argument("--yearly", action="store_true")
    p.add_argument("--quiet", action="store_true")
    p.add_argument("--profile", default="us30_baseline", help="Perfil ORB (ex: us30_trend_h1)")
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


def _run(start: str, end: str, *, profile_name: str, quiet: bool = False, year: str = "") -> RunResult:
    from strategytester5.tester import StrategyTester

    suffix = f" Y{year}" if year else " 4Y"
    bot_name = f"ORB M15 US30Cash [{profile_name}{suffix}]"

    apply(load(profile_name))
    connect_mt5()
    tester = StrategyTester(
        tester_config=_tester_cfg(bot_name, start, end),
        mt5_instance=mt5,
        logging_level=logging.WARNING if quiet else logging.INFO,
    )
    engine = ORBEngine(tester.simulated_mt5, symbols=[SYMBOL])

    if not quiet:
        trend = getattr(config, "USE_MACRO_TREND_FILTER", False)
        print(
            f"\n=== ORB {profile_name} | {start} -> {end} | "
            f"R={config.RANGE_MINUTES}m {config.ENTRY_TYPE} RR={config.PAYOFF_RR} "
            f"vol={config.USE_VOLUME_FILTER} trend={trend} ===\n"
        )

    tester.run(engine.tick)
    s = tester.report_stats
    wr = (100.0 * s.profit_trades / s.total_trades) if s.total_trades else 0.0
    row = RunResult(
        net=s.net_profit,
        trades=s.total_trades,
        win_rate=wr,
        dd_pct=s.balance_drawdown_relative,
        year=year,
        report=f"Reports/{bot_name}-report.html",
    )
    mt5.shutdown()
    return row


def _print_row(label: str, r: RunResult) -> None:
    print(
        f"{label:<12} {r.net:>+10.2f} {r.trades:>7} {r.win_rate:>5.1f}% {r.dd_pct:>5.2f}%"
    )
    if not r.year:
        print(f"  -> {r.report}")


def main() -> None:
    args = _parse_args()
    apply(load(args.profile))

    print(f"=== ORB STRESS [{args.profile}] ===")
    print(
        f"US30Cash M15 | R={config.RANGE_MINUTES}m {config.ENTRY_TYPE} "
        f"RR={config.PAYOFF_RR} vol={config.USE_VOLUME_FILTER} "
        f"trend={getattr(config, 'USE_MACRO_TREND_FILTER', False)} | risco 1% $10k\n"
    )

    if args.yearly:
        results: list[RunResult] = []
        for i, (year, start, end) in enumerate(YEAR_PERIODS, 1):
            print(f"[{i}/{len(YEAR_PERIODS)}] {year} ({start} -> {end})...", flush=True)
            results.append(_run(start, end, profile_name=args.profile, quiet=True, year=year))

        print("\n=== LUCRO LIQUIDO POR ANO ($) ===")
        print(f"{'Ano':<6} {'Lucro':>10} {'Trades':>7} {'WR%':>6} {'DD%':>6}")
        print("-" * 40)
        total_net = 0.0
        for r in results:
            total_net += r.net
            print(
                f"{r.year:<6} {r.net:>+10.0f} {r.trades:>7} {r.win_rate:>5.1f}% {r.dd_pct:>5.2f}%"
            )
        print("-" * 40)
        print(f"{'SOMA':<6} {total_net:>+10.0f}  (contas reiniciadas $10k/ano)")
        print("\nNota: 2022=jun-dez | 2026=jan-jun. Soma anual != backtest continuo 4Y.")
        return

    r = _run(args.start_date, args.end_date, profile_name=args.profile, quiet=args.quiet)
    print(f"{'Periodo':<12} {'Lucro':>10} {'Trades':>7} {'WR%':>6} {'DD%':>6}")
    print("-" * 40)
    _print_row(f"{args.start_date}", r)


if __name__ == "__main__":
    main()
