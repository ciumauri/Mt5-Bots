"""Pipeline Momentum XM — scan, cache MT5, sinais e backtest NB2 (sem EA).

  ./run.sh momentum_bot/build_cache_mt5.py
  ./run.sh momentum_bot/build_cache_mt5.py --backtest
  ./run.sh momentum_bot/build_cache_mt5.py --cache-only
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import MetaTrader5 as mt5
import pandas as pd

from mt5_connect import connect_mt5
from momentum_bot import config
from momentum_bot.backtest_simple import backtest_momentum_simple, print_summary
from momentum_bot.benchmark_xm import benchmark_returns as resolve_bench_returns
from momentum_bot.data import (
    filter_symbols_min_history,
    filter_universe_by_coverage,
    monthly_returns,
)
from momentum_bot.data_mt5 import fetch_daily_mt5, fetch_monthly_mt5, save_cache_mt5
from momentum_bot.profiles import apply, load
from momentum_bot.rebalance import suggested_rebalance
from momentum_bot.reports import plot_simple_equity
from momentum_bot.signals import build_signals


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Momentum XM — cache MT5 + sinais")
    p.add_argument("--profile", default="xm_broad", help="Perfil momentum MT5")
    p.add_argument("--refresh-universe", action="store_true", help="Re-escaneia liquidez XM")
    p.add_argument("--backtest", action="store_true", help="Roda NB2 simples")
    p.add_argument(
        "--cache-only",
        action="store_true",
        help="Só exporta sinal JSON a partir do cache .pkl",
    )
    return p.parse_args()


def _ensure_universe(*, refresh: bool) -> None:
    if getattr(config, "PROFILE_NAME", "") not in ("xm_broad",):
        return
    from momentum_bot.discover_xm import get_universe_symbols, save_cache, scan_universe
    from momentum_bot.universe_xm import SCAN_CACHE, broad_symbols

    if refresh or not SCAN_CACHE.is_file():
        print("[build_cache_mt5] scan liquidez XM (pode demorar alguns minutos)...")
        payload = scan_universe(max_total=getattr(config, "UNIVERSE_MAX", 120))
        save_cache(payload, SCAN_CACHE)
    else:
        get_universe_symbols(refresh=False)
    config.SYMBOLS = broad_symbols(max_total=getattr(config, "UNIVERSE_MAX", 120))
    print(f"[build_cache_mt5] universo: {len(config.SYMBOLS)} simbolos")


def _prepare_panel(raw_monthly: pd.DataFrame) -> tuple[pd.DataFrame, pd.Timestamp]:
    min_m = getattr(config, "MIN_SYMBOL_MONTHS", 24)
    trimmed = filter_symbols_min_history(raw_monthly, min_months=min_m)
    min_cov = getattr(config, "MIN_COVERAGE", 1.0)
    return filter_universe_by_coverage(trimmed, min_coverage=min_cov)


def _benchmark_returns(df_monthly: pd.DataFrame) -> pd.Series:
    series, col = resolve_bench_returns(df_monthly, config.BENCHMARK)
    if col != config.BENCHMARK:
        print(f"[build_cache_mt5] benchmark fallback: {config.BENCHMARK} -> {col}")
    return series


def _build_payload(top_series: pd.Series, *, panel_symbols: int = 0) -> dict:
    signal_date = top_series.index[-1]
    picks = list(top_series.iloc[-1])
    weight = round(1.0 / config.TOP_N, 4)
    rebalance_date, rebalance_note = suggested_rebalance(signal_date, config.HOLDING_MONTHS)
    prefix = str(getattr(config, "COMMENT_PREFIX", "MOMENTUM"))

    return {
        "schema": "momentum_mt5_v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "profile": config.BOT_VERSION,
        "magic_number": int(getattr(config, "MAGIC_NUMBER", 0)),
        "signal_month_end": signal_date.strftime("%Y-%m-%d"),
        "suggested_rebalance": rebalance_date,
        "rebalance_note": rebalance_note,
        "holding_months": config.HOLDING_MONTHS,
        "lookback_months": config.LOOKBACK_MONTHS,
        "top_n": config.TOP_N,
        "weight_each": weight,
        "benchmark": config.BENCHMARK,
        "universe_count": len(config.SYMBOLS),
        "panel_symbols": panel_symbols or len(picks),
        "order_comment_buy": f"{prefix}|BUY|rebalance",
        "order_comment_sell": f"{prefix}|SELL|rebalance",
        "comprar": [{"symbol": s, "weight": weight} for s in picks],
        "data_calculo": datetime.now().strftime("%Y-%m-%d"),
    }


def _write_signal_json(payload: dict) -> Path:
    config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    month = payload["signal_month_end"][:7]
    repo_path = config.REPORTS_DIR / f"momentum_mt5_signal_{month}.json"
    repo_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return repo_path


def run(
    *,
    backtest: bool,
    cache_only: bool,
    refresh_universe: bool = False,
) -> dict:
    if cache_only:
        top = pd.read_pickle(config.PKL_TOP_ETFS)
        panel_n = pd.read_pickle(config.PKL_MONTHLY).shape[1] if config.PKL_MONTHLY.is_file() else 0
        payload = _build_payload(top, panel_symbols=panel_n)
        repo_path = _write_signal_json(payload)
        print(json.dumps(payload, indent=2, ensure_ascii=True))
        print(f"\n[build_cache_mt5] sinal -> {repo_path}")
        return payload

    _ensure_universe(refresh=refresh_universe)
    connect_mt5()
    print(f"[build_cache_mt5] baixando D1 MT5 | universo={len(config.SYMBOLS)} simbolos")
    raw_monthly = fetch_monthly_mt5(config.SYMBOLS)
    filtered, cutoff = _prepare_panel(raw_monthly)
    print(f"[build_cache_mt5] cobertura desde {cutoff.date()} | {filtered.shape[1]} simbolos")

    _, _, top = build_signals(filtered)
    df_daily = fetch_daily_mt5(list(filtered.columns))
    save_cache_mt5(filtered, df_daily, top)

    print(f"[build_cache_mt5] sinais {len(top)} meses")
    print(top.tail(2))

    if backtest:
        df_returns = monthly_returns(filtered)
        bench = _benchmark_returns(filtered)
        simple = backtest_momentum_simple(top, df_returns, bench)
        print_summary(simple)
        plot_simple_equity(simple)
        simple.to_csv(config.REPORTS_DIR / "momentum_mt5_nb2.csv")

    payload = _build_payload(top, panel_symbols=filtered.shape[1])
    repo_path = _write_signal_json(payload)
    mt5.shutdown()

    print(json.dumps(payload, indent=2, ensure_ascii=True))
    print(f"\n[build_cache_mt5] cache  -> {config.DATA_DIR}")
    print(f"[build_cache_mt5] sinal  -> {repo_path}")
    return payload


def main() -> None:
    args = _parse_args()
    apply(load(args.profile))
    run(
        backtest=args.backtest,
        cache_only=args.cache_only,
        refresh_universe=args.refresh_universe,
    )


if __name__ == "__main__":
    main()
