"""Geração de sinais momentum (NB2)."""

from __future__ import annotations

import pandas as pd

from momentum_bot import config


def calculate_period_returns(df_prices: pd.DataFrame, period: int = 12) -> pd.DataFrame:
    return df_prices.ffill().pct_change(periods=period)


def assign_ranks(df_returns: pd.DataFrame) -> pd.DataFrame:
    return df_returns.rank(axis=1, ascending=False)


def get_top_etfs(df_ranks: pd.DataFrame, top_n: int = 10) -> pd.Series:
    def _pick(row: pd.Series) -> list[str]:
        valid = row.dropna()
        if valid.empty:
            return []
        k = min(top_n, len(valid))
        return valid.nsmallest(k).index.tolist()

    return df_ranks.apply(_pick, axis=1)


def build_signals(df_monthly: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series]:
    momentum = calculate_period_returns(df_monthly, config.LOOKBACK_MONTHS)
    ranks = assign_ranks(momentum)
    top = get_top_etfs(ranks, config.TOP_N)
    return momentum, ranks, top
