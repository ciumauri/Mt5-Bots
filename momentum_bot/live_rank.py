"""Ranking momentum live a partir de D1 MT5 (sem EA)."""

from __future__ import annotations

import pandas as pd

from momentum_bot import config
from momentum_bot.data import filter_symbols_min_history, filter_universe_by_coverage
from momentum_bot.data_mt5 import fetch_monthly_mt5
from momentum_bot.signals import build_signals


def compute_top_picks(
    terminal,
    symbols: list[str],
    *,
    lookback_months: int | None = None,
    top_n: int | None = None,
    min_coverage: float | None = None,
    min_symbol_months: int | None = None,
) -> tuple[list[str], pd.Timestamp]:
    """Retorna top-N e data do último fechamento mensal usado no sinal."""
    lookback = lookback_months if lookback_months is not None else config.LOOKBACK_MONTHS
    n = top_n if top_n is not None else config.TOP_N
    cov = min_coverage if min_coverage is not None else getattr(config, "MIN_COVERAGE", 1.0)
    min_m = min_symbol_months if min_symbol_months is not None else getattr(config, "MIN_SYMBOL_MONTHS", 24)

    _ = terminal  # fetch_monthly_mt5 usa mt5 global; terminal já conectado no live
    raw = fetch_monthly_mt5(symbols)
    trimmed = filter_symbols_min_history(raw, min_months=min_m)
    filtered, _ = filter_universe_by_coverage(trimmed, min_coverage=cov)
    if filtered.empty:
        raise ValueError("Painel mensal vazio após filtros de cobertura")

    _, _, top = build_signals(filtered)
    if top.empty:
        raise ValueError("Série top-N vazia")

    signal_date = top.index[-1]
    picks = list(top.iloc[-1])
    if not picks:
        momentum = filtered.pct_change(periods=lookback)
        last = momentum.iloc[-1].dropna().sort_values(ascending=False)
        picks = last.head(n).index.tolist()

    return picks[:n], pd.Timestamp(signal_date)
