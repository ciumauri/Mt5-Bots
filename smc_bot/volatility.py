"""Regime de volatilidade D1 — ATR sem look-ahead para alvo adaptativo."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone

import pandas as pd


def _bar_date(ts: int) -> date:
    return datetime.fromtimestamp(int(ts), tz=timezone.utc).replace(tzinfo=None).date()


def _true_range_series(df: pd.DataFrame) -> pd.Series:
    high = df["high"].astype(float)
    low = df["low"].astype(float)
    close = df["close"].astype(float)
    prev_close = close.shift(1)
    tr = pd.concat(
        [high - low, (high - prev_close).abs(), (low - prev_close).abs()],
        axis=1,
    ).max(axis=1)
    return tr


def atr_series(df: pd.DataFrame, period: int) -> pd.Series:
    return _true_range_series(df).rolling(period, min_periods=period).mean()


@dataclass(frozen=True)
class AtrRegimeSnapshot:
    atr_atual: float
    atr_mediano: float
    atr_ratio: float


def atr_regime_from_d1(
    df_d1: pd.DataFrame,
    session_date: date,
    *,
    period: int = 14,
    median_lookback: int = 14,
) -> AtrRegimeSnapshot | None:
    """ATR D1 do ultimo dia fechado + mediana historica (sem look-ahead)."""
    if df_d1.empty or "time" not in df_d1.columns:
        return None

    work = df_d1.sort_values("time").copy()
    work["session_date"] = work["time"].map(lambda t: _bar_date(int(t)))
    closed = work[work["session_date"] < session_date]
    if len(closed) < period + 1:
        return None

    atr = atr_series(closed, period).dropna()
    if atr.empty:
        return None

    atr_atual = float(atr.iloc[-1])
    hist = atr.iloc[-median_lookback:] if len(atr) >= median_lookback else atr
    atr_mediano = float(hist.median())
    if atr_mediano <= 0:
        return None

    return AtrRegimeSnapshot(
        atr_atual=atr_atual,
        atr_mediano=atr_mediano,
        atr_ratio=atr_atual / atr_mediano,
    )
