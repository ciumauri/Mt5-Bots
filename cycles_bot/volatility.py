"""Filtros de volatilidade — volume spike + teto ATR H1 (portado do Breakout)."""

from __future__ import annotations

import pandas as pd

from cycles_bot import config
from cycles_bot.helpers import get_rates


def _atr_ratio_h1(terminal, symbol: str, period: int) -> float | None:
    try:
        import MetaTrader5 as mt5

        tf = mt5.TIMEFRAME_H1
    except ImportError:
        tf = 16385

    df = get_rates(terminal, symbol, tf, period + 25)
    if df is None or len(df) < period + 2:
        return None

    high = df["high"].astype(float)
    low = df["low"].astype(float)
    close = df["close"].astype(float)
    prev = close.shift(1)
    tr = pd.concat(
        [high - low, (high - prev).abs(), (low - prev).abs()],
        axis=1,
    ).max(axis=1)
    atr_s = tr.rolling(period, min_periods=period).mean().dropna()
    if len(atr_s) < 2:
        return None
    atr_now = float(atr_s.iloc[-1])
    hist = atr_s.iloc[-20:] if len(atr_s) >= 20 else atr_s
    med = float(hist.median())
    if med <= 0:
        return None
    return atr_now / med


def vol_guard_allows(terminal, symbol: str, row: dict, df_m15: pd.DataFrame) -> bool:
    """Bloqueia entrada se volume insuficiente ou ATR H1 em regime de pânico."""
    if not bool(getattr(config, "USE_VOL_GUARD", False)):
        return True

    if bool(getattr(config, "USE_VOLUME_FILTER", True)):
        spike = float(getattr(config, "VOL_SPIKE_MIN", 1.0))
        vol_now = float(row.get("tick_volume", 0))
        window = df_m15.iloc[:-1] if len(df_m15) > 1 else df_m15
        vol_mean = float(window["tick_volume"].mean()) if len(window) else 0.0
        if vol_mean <= 0 or vol_now <= vol_mean * spike:
            return False

    ceiling = getattr(config, "ATR_CEILING_RATIO", None)
    if ceiling is not None:
        period = int(getattr(config, "ATR_PERIOD", 14))
        ratio = _atr_ratio_h1(terminal, symbol, period)
        if ratio is not None and ratio >= float(ceiling):
            return False

    return True


def vol_guard_allows_offline(row: dict, df_hist: pd.DataFrame) -> bool:
    """Backtest offline — ATR M15 como proxy quando nao ha terminal H1."""
    if not bool(getattr(config, "USE_VOL_GUARD", False)):
        return True

    if df_hist is None or len(df_hist) < 5:
        return True

    if bool(getattr(config, "USE_VOLUME_FILTER", True)):
        spike = float(getattr(config, "VOL_SPIKE_MIN", 1.0))
        vol_now = float(row.get("tick_volume", 0))
        window = df_hist.iloc[:-1] if len(df_hist) > 1 else df_hist
        vol_mean = float(window["tick_volume"].mean()) if len(window) else 0.0
        if vol_mean <= 0 or vol_now <= vol_mean * spike:
            return False

    ceiling = getattr(config, "ATR_CEILING_RATIO", None)
    if ceiling is not None and len(df_hist) >= 20:
        high = df_hist["high"].astype(float)
        low = df_hist["low"].astype(float)
        close = df_hist["close"].astype(float)
        prev = close.shift(1)
        tr = pd.concat(
            [high - low, (high - prev).abs(), (low - prev).abs()],
            axis=1,
        ).max(axis=1)
        period = int(getattr(config, "ATR_PERIOD", 14))
        atr_s = tr.rolling(period, min_periods=period).mean().dropna()
        if len(atr_s) >= 2:
            atr_now = float(atr_s.iloc[-1])
            hist = atr_s.iloc[-20:] if len(atr_s) >= 20 else atr_s
            med = float(hist.median())
            if med > 0 and atr_now / med >= float(ceiling):
                return False

    return True
