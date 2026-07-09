"""Walk-forward Momentum XM — IS/OOS via NB2 (retornos mensais).

  ./run.sh momentum_bot/backtest_oos.py is2025
  ./run.sh momentum_bot/backtest_oos.py oos2026
  ./run.sh momentum_bot/backtest_oos.py full
  ./run.sh momentum_bot/backtest_oos.py is2025 --profile xm_broad
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd

from momentum_bot import config
from momentum_bot.backtest_simple import backtest_momentum_simple, print_summary
from momentum_bot.benchmark_xm import benchmark_returns as resolve_bench_returns
from momentum_bot.data import filter_symbols_min_history, filter_universe_by_coverage, monthly_returns
from momentum_bot.data_mt5 import fetch_monthly_mt5
from momentum_bot.profiles import apply, load
from momentum_bot.signals import build_signals
from mt5_connect import connect_mt5
import MetaTrader5 as mt5

_PERIODS = {
    "is2025": ("IS 2025", "2025-01-01", "2025-12-31"),
    "oos2026": ("OOS 2026", "2026-01-01", "2026-06-30"),
    "is2018_2024": ("IS 2018-2024", "2018-01-01", "2024-12-31"),
    "full": ("FULL", "2018-03-01", "2026-06-30"),
}


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Momentum XM walk-forward (NB2)")
    p.add_argument("period", choices=list(_PERIODS), nargs="?", default="full")
    p.add_argument("--profile", default="xm_broad")
    p.add_argument("--use-cache", action="store_true", help="Usa PKL em vez de MT5")
    return p.parse_args()


def _load_panel(use_cache: bool) -> pd.DataFrame:
    if use_cache and config.PKL_MONTHLY.is_file():
        return pd.read_pickle(config.PKL_MONTHLY)
    connect_mt5()
    print(f"[oos] fetch {len(config.SYMBOLS)} simbolos...")
    raw = fetch_monthly_mt5(config.SYMBOLS)
    mt5.shutdown()
    raw = filter_symbols_min_history(raw, min_months=getattr(config, "MIN_SYMBOL_MONTHS", 24))
    min_cov = getattr(config, "MIN_COVERAGE", 1.0)
    filtered, cutoff = filter_universe_by_coverage(raw, min_coverage=min_cov)
    print(f"[oos] painel {filtered.shape[1]} simbolos desde {cutoff.date()}")
    return filtered


def _period_stats(results: pd.DataFrame, start: str, end: str) -> dict:
    sub = results.loc[start:end]
    if sub.empty:
        return {"months": 0}
    s0, s1 = sub["Strategy_Index"].iloc[0], sub["Strategy_Index"].iloc[-1]
    b0, b1 = sub["SPY_Index"].iloc[0], sub["SPY_Index"].iloc[-1]
    strat = s1 / s0 - 1
    bench = b1 / b0 - 1
    eq = (1 + sub["Strategy_Return"]).cumprod()
    mdd = float((eq / eq.cummax() - 1).min())
    return {
        "months": len(sub),
        "strategy_pct": strat * 100,
        "benchmark_pct": bench * 100,
        "alpha_pp": (strat - bench) * 100,
        "max_dd_pct": mdd * 100,
    }


def main() -> None:
    args = _parse_args()
    apply(load(args.profile))
    label, start, end = _PERIODS[args.period]

    panel = _load_panel(args.use_cache)
    _, _, top = build_signals(panel)
    rets = monthly_returns(panel)
    bench, bench_col = resolve_bench_returns(panel, config.BENCHMARK)
    if bench_col != config.BENCHMARK:
        print(f"[oos] benchmark fallback: {config.BENCHMARK} -> {bench_col}")
    results = backtest_momentum_simple(top, rets, bench)

    stats = _period_stats(results, start, end)
    print(f"\n=== Momentum XM | {label} | perfil={args.profile} ===")
    print(f"Periodo: {start} -> {end}")
    for k, v in stats.items():
        if isinstance(v, float):
            print(f"  {k}: {v:.2f}")
        else:
            print(f"  {k}: {v}")

    print_summary(results.loc[start:end] if stats["months"] else results)

    from portfolio.validation_engine import PortfolioValidationEngine

    sub = results.loc[start:end]
    if not sub.empty:
        trades = pd.DataFrame({"date": sub.index, "pnl_percent": sub["Strategy_Return"].values})
        v = PortfolioValidationEngine(trades).veredito()
        print(f"\nVeredito: {'APROVADA' if v.get('aprovada') else 'REJEITADA'}")
        print(f"  checks: {v.get('checks')}")


if __name__ == "__main__":
    main()
