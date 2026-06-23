"""Backtest dos 4 snipers locked — periodo configuravel (default: ultimos 4 anos).

  ./run.sh portfolio/backtest_locked.py
  ./run.sh portfolio/backtest_locked.py --yearly
  ./run.sh portfolio/backtest_locked.py --from 01.01.2022 --to 01.06.2026

NAO altera perfis locked; so sobrescreve datas no tester.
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

from breakout_bot.engine import BreakoutEngine
from breakout_bot.profiles import apply as apply_breakout
from breakout_bot.profiles import load as load_breakout
from breakout_bot.profiles import core as breakout_core
from didi_bot.engine import DidiBotEngine
from didi_bot.profiles import apply as apply_didi
from didi_bot.profiles import load as load_didi
from didi_bot.profiles import v14_strict_core as didi_core
from mt5_connect import connect_mt5
from orb_bot.engine import ORBEngine
from orb_bot.profiles import apply as apply_orb
from orb_bot.profiles import load as load_orb
from orb_bot.profiles import core as orb_core

DEFAULT_START = "01.06.2022"
DEFAULT_END = "01.06.2026 00:00"

_DIDI_LOCKED = (
    ("EURUSD", "eurusd_v14_strict", "Didi Agulhada v1.4 Strict EURUSD [LOCKED 4Y]"),
    ("AUDUSD", "audusd_v14_strict", "Didi Agulhada v1.4 Strict AUDUSD [LOCKED 4Y]"),
)
_BREAKOUT_LOCKED = (
    ("GOLD", "gold_locked", "Breakout H1 GOLD [LOCKED 4Y]"),
)
_ORB_LOCKED = (
    ("US30Cash", "us30_locked", "ORB M15 US30Cash [LOCKED 4Y]"),
)

YEAR_PERIODS = (
    ("2022", "01.06.2022", "31.12.2022 23:59"),
    ("2023", "01.01.2023", "31.12.2023 23:59"),
    ("2024", "01.01.2024", "31.12.2024 23:59"),
    ("2025", "01.01.2025", "31.12.2025 23:59"),
    ("2026", "01.01.2026", "01.06.2026 00:00"),
)


@dataclass
class RunResult:
    name: str
    symbol: str
    net: float
    trades: int
    win_rate: float
    dd_pct: float
    report: str
    year: str = ""


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Backtest 4 snipers locked")
    p.add_argument("--from", dest="start_date", default=DEFAULT_START, help="Data inicio DD.MM.YYYY")
    p.add_argument("--to", dest="end_date", default=DEFAULT_END, help="Data fim DD.MM.YYYY")
    p.add_argument(
        "--only",
        choices=("all", "didi", "breakout", "orb", "eurusd", "audusd", "gold", "us30"),
        default="all",
        help="Rodar subset dos snipers",
    )
    p.add_argument(
        "--yearly",
        action="store_true",
        help="Breakdown ano a ano (2022 parcial ate jun/2026)",
    )
    p.add_argument(
        "--quiet",
        action="store_true",
        help="Menos logs (util com --yearly)",
    )
    return p.parse_args()


def _didi_tester_cfg(bot_name: str, symbol: str, start: str, end: str) -> dict:
    return {
        "bot_name": bot_name,
        "symbols": [symbol],
        "timeframe": "H1",
        "start_date": start,
        "end_date": end,
        "modelling": didi_core.BACKTEST_RANGE["modelling"],
        "leverage": didi_core.BACKTEST_RANGE["leverage"],
        "deposit": didi_core.BACKTEST_RANGE["deposit"],
    }


def _breakout_tester_cfg(bot_name: str, symbol: str, start: str, end: str) -> dict:
    return {
        "bot_name": bot_name,
        "symbols": [symbol],
        "timeframe": breakout_core.BACKTEST_RANGE.get("timeframe", "H1"),
        "start_date": start,
        "end_date": end,
        "modelling": breakout_core.BACKTEST_RANGE["modelling"],
        "leverage": breakout_core.BACKTEST_RANGE["leverage"],
        "deposit": breakout_core.BACKTEST_RANGE["deposit"],
    }


def _orb_tester_cfg(bot_name: str, symbol: str, start: str, end: str) -> dict:
    return {
        "bot_name": bot_name,
        "symbols": [symbol],
        "timeframe": "M15",
        "start_date": start,
        "end_date": end,
        "modelling": orb_core.BACKTEST_RANGE["modelling"],
        "leverage": orb_core.BACKTEST_RANGE["leverage"],
        "deposit": orb_core.BACKTEST_RANGE["deposit"],
    }


def _stats_row(name: str, symbol: str, tester, year: str = "") -> RunResult:
    s = tester.report_stats
    wr = (100.0 * s.profit_trades / s.total_trades) if s.total_trades else 0.0
    report = f"Reports/{tester.tester_config['bot_name']}-report.html"
    return RunResult(
        name=name,
        symbol=symbol,
        net=s.net_profit,
        trades=s.total_trades,
        win_rate=wr,
        dd_pct=s.balance_drawdown_relative,
        report=report,
        year=year,
    )


def _log_level(quiet: bool) -> int:
    return logging.WARNING if quiet else logging.INFO


def _validate_after(tester, kind: str, symbol: str, year: str, quiet: bool) -> None:
    from portfolio.validate_runner import validate_tester

    slug = f"{kind}_{symbol.lower()}_{year or 'full'}"
    validate_tester(tester, slug, export_csv=True, print_report=not quiet)


def _run_didi(
    symbol: str,
    profile: str,
    bot_name: str,
    start: str,
    end: str,
    *,
    quiet: bool = False,
    year: str = "",
) -> RunResult:
    from strategytester5.tester import StrategyTester

    apply_didi(load_didi(profile))
    tester_config = _didi_tester_cfg(bot_name, symbol, start, end)

    connect_mt5()
    tester = StrategyTester(
        tester_config=tester_config,
        mt5_instance=mt5,
        logging_level=_log_level(quiet),
    )
    engine = DidiBotEngine(tester.simulated_mt5, symbols=[symbol])
    if not quiet:
        print(f"\n=== Didi | {symbol} | {start} -> {end} ===\n")
    tester.run(engine.tick)
    row = _stats_row(bot_name, symbol, tester, year=year)
    _validate_after(tester, "didi", symbol, year, quiet)
    mt5.shutdown()
    return row


def _run_breakout(
    symbol: str,
    profile: str,
    bot_name: str,
    start: str,
    end: str,
    *,
    quiet: bool = False,
    year: str = "",
) -> RunResult:
    from strategytester5.tester import StrategyTester

    apply_breakout(load_breakout(profile))
    tester_config = _breakout_tester_cfg(bot_name, symbol, start, end)

    connect_mt5()
    tester = StrategyTester(
        tester_config=tester_config,
        mt5_instance=mt5,
        logging_level=_log_level(quiet),
    )
    engine = BreakoutEngine(tester.simulated_mt5, symbols=[symbol])
    if not quiet:
        print(f"\n=== Breakout | {symbol} | {start} -> {end} ===\n")
    tester.run(engine.tick)
    row = _stats_row(bot_name, symbol, tester, year=year)
    _validate_after(tester, "breakout", symbol, year, quiet)
    mt5.shutdown()
    return row


def _run_orb(
    symbol: str,
    profile: str,
    bot_name: str,
    start: str,
    end: str,
    *,
    quiet: bool = False,
    year: str = "",
) -> RunResult:
    from strategytester5.tester import StrategyTester

    apply_orb(load_orb(profile))
    tester_config = _orb_tester_cfg(bot_name, symbol, start, end)

    connect_mt5()
    tester = StrategyTester(
        tester_config=tester_config,
        mt5_instance=mt5,
        logging_level=_log_level(quiet),
    )
    engine = ORBEngine(tester.simulated_mt5, symbols=[symbol])
    if not quiet:
        print(f"\n=== ORB | {symbol} | {start} -> {end} ===\n")
    tester.run(engine.tick)
    row = _stats_row(bot_name, symbol, tester, year=year)
    _validate_after(tester, "orb", symbol, year, quiet)
    mt5.shutdown()
    return row


def _should_run(only: str, kind: str, symbol: str) -> bool:
    if only == "all":
        return True
    if only == kind:
        return True
    key = symbol.lower().replace("cash", "")
    if only == "us30" and key.startswith("us30"):
        return True
    return only == symbol.lower()


def _run_all(args: argparse.Namespace, start: str, end: str, *, year: str = "") -> list[RunResult]:
    results: list[RunResult] = []
    quiet = args.quiet or bool(year)

    for symbol, profile, bot_name in _DIDI_LOCKED:
        if _should_run(args.only, "didi", symbol):
            name = f"Didi {symbol} Y{year}" if year else bot_name
            results.append(
                _run_didi(symbol, profile, name, start, end, quiet=quiet, year=year)
            )

    for symbol, profile, bot_name in _BREAKOUT_LOCKED:
        if _should_run(args.only, "breakout", symbol):
            name = f"Breakout {symbol} Y{year}" if year else bot_name
            results.append(
                _run_breakout(symbol, profile, name, start, end, quiet=quiet, year=year)
            )

    for symbol, profile, bot_name in _ORB_LOCKED:
        if _should_run(args.only, "orb", symbol):
            name = f"ORB {symbol} Y{year}" if year else bot_name
            results.append(_run_orb(symbol, profile, name, start, end, quiet=quiet, year=year))

    return results


def _print_summary(results: list[RunResult]) -> None:
    print("\n=== RESUMO ===")
    print(f"{'Bot':<42} {'Lucro':>10} {'Trades':>7} {'WR%':>6} {'DD%':>6}")
    print("-" * 75)
    total_net = 0.0
    for r in results:
        total_net += r.net
        print(
            f"{r.symbol:<42} {r.net:>+10.2f} {r.trades:>7} {r.win_rate:>5.1f}% {r.dd_pct:>5.2f}%"
        )
        if not r.year:
            print(f"  -> {r.report}")
    print("-" * 75)
    print(f"{'TOTAL (nao correlacionado)':<42} {total_net:>+10.2f}")


def _print_yearly_matrix(results: list[RunResult]) -> None:
    years = [y for y, _, _ in YEAR_PERIODS]
    symbols = []
    for symbol, _, _ in _DIDI_LOCKED:
        if any(r.symbol == symbol for r in results):
            symbols.append(symbol)
    for symbol, _, _ in _BREAKOUT_LOCKED:
        if any(r.symbol == symbol for r in results):
            symbols.append(symbol)
    for symbol, _, _ in _ORB_LOCKED:
        if any(r.symbol == symbol for r in results):
            symbols.append(symbol)

    by_key = {(r.year, r.symbol): r for r in results}

    print("\n=== LUCRO LIQUIDO POR ANO ($) ===")
    header = f"{'Ano':<6}" + "".join(f"{s:>10}" for s in symbols) + f"{'Total':>10}"
    print(header)
    print("-" * len(header))

    grand = {s: 0.0 for s in symbols}
    for year in years:
        row_total = 0.0
        cells = []
        for symbol in symbols:
            r = by_key.get((year, symbol))
            net = r.net if r else 0.0
            trades = r.trades if r else 0
            grand[symbol] += net
            row_total += net
            cells.append(f"{net:>+9.0f}" if trades else f"{'—':>10}")
        print(f"{year:<6}" + "".join(cells) + f"{row_total:>+10.0f}")

    print("-" * len(header))
    print(
        f"{'SOMA':<6}"
        + "".join(f"{grand[s]:>+10.0f}" for s in symbols)
        + f"{sum(grand.values()):>+10.0f}"
    )

    print("\n=== TRADES POR ANO ===")
    print(header.replace("Total", "Total"))
    print("-" * len(header))
    for year in years:
        row_total = 0
        cells = []
        for symbol in symbols:
            r = by_key.get((year, symbol))
            n = r.trades if r else 0
            row_total += n
            cells.append(f"{n:>10}" if n else f"{'—':>10}")
        print(f"{year:<6}" + "".join(cells) + f"{row_total:>10}")

    print("\n=== WIN RATE POR ANO (%) ===")
    print(header)
    print("-" * len(header))
    for year in years:
        cells = []
        for symbol in symbols:
            r = by_key.get((year, symbol))
            if r and r.trades:
                cells.append(f"{r.win_rate:>9.1f}%")
            else:
                cells.append(f"{'—':>10}")
        print(f"{year:<6}" + "".join(cells))

    print("\nNota: 2022 = jun-dez | 2026 = jan-jun. Contas isoladas $10k cada bot.")

def main() -> None:
    args = _parse_args()

    if args.yearly:
        print("=== BACKTEST ANUAL — 4 SNIPERS [LOCKED] ===")
        print("Risco 1% | deposito $10k por bot | Open price only\n")
        all_results: list[RunResult] = []
        for i, (year, start, end) in enumerate(YEAR_PERIODS, 1):
            print(f"[{i}/{len(YEAR_PERIODS)}] {year} ({start} -> {end})...")
            all_results.extend(_run_all(args, start, end, year=year))
        _print_yearly_matrix(all_results)
        return

    start, end = args.start_date, args.end_date
    print("=== BACKTEST 4 SNIPERS [LOCKED] ===")
    print(f"Periodo: {start} -> {end} | risco 1% | deposito $10k\n")

    results = _run_all(args, start, end)
    _print_summary(results)

    from portfolio.validate_runner import run_correlation_matrix

    run_correlation_matrix()
    print("\nRelatorios HTML em Reports/ | CSVs em ValidationExports/")


if __name__ == "__main__":
    main()
