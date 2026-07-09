"""NB2 — download, sinais mensais e backtest simples.

  python -m momentum_bot.build_signals
  python -m momentum_bot.build_signals --refresh --source yf
"""

from __future__ import annotations

import argparse

from momentum_bot import config
from momentum_bot.backtest_simple import backtest_momentum_simple, print_summary
from momentum_bot.data import (
    daily_close_panel,
    ensure_data_dir,
    fetch_daily_ohlc,
    fetch_monthly_prices,
    filter_universe_by_coverage,
    monthly_returns,
    save_cache,
)
from momentum_bot.reports import plot_simple_equity
from momentum_bot.signals import build_signals


def run(*, refresh: bool = False, source: str | None = None, skip_daily: bool = False) -> None:
    ensure_data_dir()

    print("[build_signals] baixando preços mensais...")
    raw_monthly = fetch_monthly_prices(source=source)
    filtered, cutoff = filter_universe_by_coverage(raw_monthly)
    print(f"[build_signals] universo filtrado desde {cutoff.date()} ({filtered.shape[1]} ETFs)")

    momentum, ranks, top_etfs = build_signals(filtered)
    df_returns = monthly_returns(filtered)

    # SPY benchmark
    if config.BENCHMARK not in filtered.columns:
        spy_monthly = fetch_monthly_prices(
            tickers=[config.BENCHMARK],
            source=source,
        )
        spy_returns = monthly_returns(spy_monthly)[config.BENCHMARK]
    else:
        spy_returns = df_returns[config.BENCHMARK]

    df_daily = None
    if not skip_daily:
        print("[build_signals] baixando OHLC diário (pode demorar)...")
        df_daily = fetch_daily_ohlc(source=source)
        close = daily_close_panel(df_daily)
        save_cache(filtered, df_daily, top_etfs)
    else:
        save_cache(filtered, None, top_etfs)

    print(f"[build_signals] momentum scores: {momentum.shape}")
    print(f"[build_signals] top_etfs: {len(top_etfs)} meses")
    print(top_etfs.tail(3))

    simple = backtest_momentum_simple(top_etfs, df_returns, spy_returns)
    print_summary(simple)
    plot_simple_equity(simple)
    print(f"[build_signals] artefatos em {config.DATA_DIR}")


def main() -> None:
    parser = argparse.ArgumentParser(description="NB2 — sinais + backtest simples")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--source", default=None, help="yf | FMP | EOD")
    parser.add_argument("--skip-daily", action="store_true", help="pula OHLC (só sinais)")
    args = parser.parse_args()
    run(refresh=args.refresh, source=args.source, skip_daily=args.skip_daily)


if __name__ == "__main__":
    main()
