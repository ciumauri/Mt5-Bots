"""Filtros de volatilidade — volume spike + teto ATR H1 (portado do Breakout)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from cycles_bot import config
from cycles_bot.helpers import get_rates

LOG_PATH = Path(__file__).resolve().parent.parent / "Reports" / "cycles_bot.log"


def _append_telemetry(line: str) -> None:
    print(line)
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        with LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(f"{ts} | {line}\n")
    except OSError:
        pass


def log_vol_reject(symbol: str, reason: str, *, vol_ratio: float | None = None, atr_ratio: float | None = None) -> None:
    if reason == "volume_spike":
        tag = "[VOL_GUARD REJECT]"
        extra = f" vol_ratio={vol_ratio:.2f}" if vol_ratio is not None else ""
    else:
        tag = "[ATR_CEILING REJECT]"
        extra = f" atr_ratio={atr_ratio:.2f}" if atr_ratio is not None else ""
    _append_telemetry(f"{tag} {symbol}{extra}")


def log_entry_setup(symbol: str, direction: str, *, is_virada: bool = False) -> None:
    kind = "virada" if is_virada else "ca_c1"
    _append_telemetry(f"[CYCLES SETUP] {symbol} {direction.upper()} kind={kind}")


def vol_guard_reason(terminal, symbol: str, row: dict, df_m15: pd.DataFrame) -> tuple[str | None, dict]:
    """None = permitido; senao 'volume_spike' | 'atr_ceiling'."""
    meta: dict = {}
    if not bool(getattr(config, "USE_VOL_GUARD", False)):
        return None, meta

    if bool(getattr(config, "USE_VOLUME_FILTER", True)):
        spike = float(getattr(config, "VOL_SPIKE_MIN", 1.0))
        vol_now = float(row.get("tick_volume", 0))
        window = df_m15.iloc[:-1] if len(df_m15) > 1 else df_m15
        vol_mean = float(window["tick_volume"].mean()) if len(window) else 0.0
        if vol_mean > 0:
            meta["vol_ratio"] = vol_now / vol_mean
        if vol_mean <= 0 or vol_now <= vol_mean * spike:
            return "volume_spike", meta

    ceiling = getattr(config, "ATR_CEILING_RATIO", None)
    if ceiling is not None:
        period = int(getattr(config, "ATR_PERIOD", 14))
        ratio = _atr_ratio_h1(terminal, symbol, period)
        if ratio is not None:
            meta["atr_ratio"] = ratio
        if ratio is not None and ratio >= float(ceiling):
            return "atr_ceiling", meta

    return None, meta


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
    reason, meta = vol_guard_reason(terminal, symbol, row, df_m15)
    if reason is None:
        return True
    log_vol_reject(
        symbol,
        reason,
        vol_ratio=meta.get("vol_ratio"),
        atr_ratio=meta.get("atr_ratio"),
    )
    return False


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
