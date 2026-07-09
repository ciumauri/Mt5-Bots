"""Helpers de benchmark para painel XM."""

from __future__ import annotations

import pandas as pd

# Ordem de fallback quando o benchmark preferido nao tem D1 no terminal
BENCHMARK_FALLBACKS: tuple[str, ...] = (
    "US30Cash",
    "EU50Cash",
    "GerTech30Cash",
    "GOLD",
    "BTCUSD",
    "EURUSD",
)


def resolve_benchmark_column(
    df_monthly: pd.DataFrame,
    preferred: str,
    *,
    min_months: int = 24,
) -> str:
    """Retorna coluna de benchmark disponivel no painel."""
    candidates = [preferred, *BENCHMARK_FALLBACKS]
    seen: set[str] = set()
    for name in candidates:
        if name in seen or name not in df_monthly.columns:
            continue
        seen.add(name)
        if df_monthly[name].notna().sum() >= min_months:
            return name
    raise ValueError(
        f"Nenhum benchmark disponivel (tentou: {candidates}). "
        f"Colunas: {list(df_monthly.columns)[:10]}..."
    )


def benchmark_returns(df_monthly: pd.DataFrame, preferred: str) -> tuple[pd.Series, str]:
    col = resolve_benchmark_column(df_monthly, preferred)
    rets = df_monthly.pct_change(fill_method="ffill").dropna(how="all")
    return rets[col], col
