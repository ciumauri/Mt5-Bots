"""Stress test Momentum XM — breakdown anual NB2.

  ./run.sh momentum_bot/backtest_stress.py --yearly
  ./run.sh momentum_bot/backtest_stress.py --yearly --quiet --profile xm_broad
  ./run.sh momentum_bot/backtest_stress.py --use-cache --yearly
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd

from momentum_bot import config
from momentum_bot.backtest_simple import backtest_momentum_simple
from momentum_bot.benchmark_xm import benchmark_returns as resolve_bench_returns
from momentum_bot.data import filter_symbols_min_history, filter_universe_by_coverage, monthly_returns
from momentum_bot.data_mt5 import fetch_monthly_mt5
from momentum_bot.profiles import apply, load
from momentum_bot.signals import build_signals
from mt5_connect import connect_mt5
import MetaTrader5 as mt5

YEAR_PERIODS = (
    ("2018", "2018-01-01", "2018-12-31"),
    ("2019", "2019-01-01", "2019-12-31"),
    ("2020", "2020-01-01", "2020-12-31"),
    ("2021", "2021-01-01", "2021-12-31"),
    ("2022", "2022-01-01", "2022-12-31"),
    ("2023", "2023-01-01", "2023-12-31"),
    ("2024", "2024-01-01", "2024-12-31"),
    ("2025", "2025-01-01", "2025-12-31"),
    ("2026", "2026-01-01", "2026-06-30"),
)


@dataclass
class YearResult:
    year: str
    strategy_pct: float
    benchmark_pct: float
    alpha_pp: float
    max_dd_pct: float
    months: int


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Momentum XM stress (anual)")
    p.add_argument("--yearly", action="store_true")
    p.add_argument("--quiet", action="store_true")
    p.add_argument("--profile", default="xm_broad")
    p.add_argument("--use-cache", action="store_true")
    return p.parse_args()


def _load_panel(use_cache: bool) -> pd.DataFrame:
    if use_cache and config.PKL_MONTHLY.is_file():
        return pd.read_pickle(config.PKL_MONTHLY)
    connect_mt5()
    raw = fetch_monthly_mt5(config.SYMBOLS)
    mt5.shutdown()
    raw = filter_symbols_min_history(raw, min_months=getattr(config, "MIN_SYMBOL_MONTHS", 24))
    filtered, _ = filter_universe_by_coverage(raw, min_coverage=getattr(config, "MIN_COVERAGE", 1.0))
    return filtered


def _year_slice(results: pd.DataFrame, start: str, end: str, year: str) -> YearResult:
    sub = results.loc[start:end]
    if sub.empty:
        return YearResult(year, 0, 0, 0, 0, 0)
    s = sub["Strategy_Index"].iloc[-1] / sub["Strategy_Index"].iloc[0] - 1
    b = sub["SPY_Index"].iloc[-1] / sub["SPY_Index"].iloc[0] - 1
    eq = (1 + sub["Strategy_Return"]).cumprod()
    mdd = float((eq / eq.cummax() - 1).min())
    return YearResult(year, s * 100, b * 100, (s - b) * 100, mdd * 100, len(sub))


def main() -> None:
    args = _parse_args()
    apply(load(args.profile))

    panel = _load_panel(args.use_cache)
    _, _, top = build_signals(panel)
    rets = monthly_returns(panel)
    bench, bench_col = resolve_bench_returns(panel, config.BENCHMARK)
    if bench_col != config.BENCHMARK:
        print(f"[stress] benchmark fallback: {config.BENCHMARK} -> {bench_col}")
    results = backtest_momentum_simple(top, rets, bench)

    if not args.yearly:
        print("Use --yearly para breakdown anual.")
        return

    rows: list[YearResult] = []
    for year, start, end in YEAR_PERIODS:
        rows.append(_year_slice(results, start, end, year))

    print(f"\n=== Momentum XM STRESS | {args.profile} | {panel.shape[1]} simbolos ===")
    print(f"{'Ano':<6} {'Strat%':>8} {'Bench%':>8} {'Alpha':>8} {'MaxDD%':>8} {'Meses':>6}")
    print("-" * 50)
    for r in rows:
        if r.months == 0:
            continue
        flag = " <<" if r.alpha_pp < 0 else ""
        if not args.quiet or r.alpha_pp < 0:
            print(
                f"{r.year:<6} {r.strategy_pct:>8.1f} {r.benchmark_pct:>8.1f} "
                f"{r.alpha_pp:>+8.1f} {r.max_dd_pct:>8.1f} {r.months:>6}{flag}"
            )

    neg = sum(1 for r in rows if r.months and r.alpha_pp < 0)
    pos = sum(1 for r in rows if r.months and r.alpha_pp >= 0)
    print(f"\nAnos alpha+: {pos} | alpha-: {neg}")


if __name__ == "__main__":
    main()
