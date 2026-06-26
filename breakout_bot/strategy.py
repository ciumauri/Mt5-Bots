from dataclasses import dataclass

import numpy as np
import pandas as pd

from breakout_bot import config
from breakout_bot.helpers import get_rates


@dataclass
class Signal:
    symbol: str
    direction: str
    entry: float
    sl: float
    tp: float
    comment: str


class BreakoutStrategy:
    def __init__(self, terminal):
        self.terminal = terminal
        self._last_bar: dict[str, int] = {}

    @staticmethod
    def _atr_last(df, period: int) -> float | None:
        if len(df) < period + 1:
            return None
        high = df["high"].astype(float)
        low = df["low"].astype(float)
        close = df["close"].astype(float)
        prev = close.shift(1)
        tr = pd.concat(
            [high - low, (high - prev).abs(), (low - prev).abs()],
            axis=1,
        ).max(axis=1)
        atr = tr.rolling(period, min_periods=period).mean()
        val = atr.iloc[-1]
        return float(val) if pd.notna(val) else None

    def _atr_vol_allows(self, df, support: float, resistance: float) -> bool:
        ceiling = getattr(config, "ATR_CEILING_RATIO", None)
        floor_mult = float(getattr(config, "MIN_RANGE_ATR_MULT", 0.0))
        if ceiling is None and floor_mult <= 0:
            return True

        period = int(getattr(config, "ATR_PERIOD", 14))
        atr = self._atr_last(df, period)
        if atr is None or atr <= 0:
            return True

        if ceiling is not None:
            high = df["high"].astype(float)
            low = df["low"].astype(float)
            close = df["close"].astype(float)
            prev = close.shift(1)
            tr = pd.concat(
                [high - low, (high - prev).abs(), (low - prev).abs()],
                axis=1,
            ).max(axis=1)
            atr_s = tr.rolling(period, min_periods=period).mean().dropna()
            if len(atr_s) >= 2:
                atr_now = float(atr_s.iloc[-1])
                hist = atr_s.iloc[-20:] if len(atr_s) >= 20 else atr_s
                med = float(hist.median())
                if med > 0 and atr_now / med >= float(ceiling):
                    return False

        if floor_mult > 0:
            if (resistance - support) < atr * floor_mult:
                return False
        return True

    def analyze(self, symbol: str) -> Signal | None:
        tick = self.terminal.symbol_info_tick(symbol)
        if tick is None:
            return None

        df = get_rates(self.terminal, symbol, config.TIMEFRAME, config.WINDOW)
        if df is None or len(df) < config.WINDOW:
            return None

        bar_time = int(df["time"].iloc[-1])
        if self._last_bar.get(symbol) == bar_time:
            return None
        self._last_bar[symbol] = bar_time

        shift = max(config.SHIFT, 1)
        window = df.iloc[:-shift]
        if len(window) < 2:
            return None

        support = float(np.min(window["low"]))
        resistance = float(np.max(window["high"]))
        close = float(df["close"].iloc[-1])

        if config.USE_VOLUME_FILTER:
            vol_now = float(df["tick_volume"].iloc[-1])
            vol_mean = float(window["tick_volume"].mean())
            min_ratio = float(getattr(config, "VOL_SPIKE_MIN", 1.0))
            if vol_mean <= 0 or vol_now <= vol_mean * min_ratio:
                return None

        if not self._atr_vol_allows(df, support, resistance):
            return None

        if close > resistance:
            entry = tick.ask
            sl_dist = entry - support
            if sl_dist <= 0:
                return None
            return Signal(
                symbol=symbol,
                direction="buy",
                entry=entry,
                sl=support,
                tp=entry + sl_dist * config.RR_RATIO,
                comment="Breakout long",
            )

        if close < support:
            entry = tick.bid
            sl_dist = resistance - entry
            if sl_dist <= 0:
                return None
            return Signal(
                symbol=symbol,
                direction="sell",
                entry=entry,
                sl=resistance,
                tp=entry - sl_dist * config.RR_RATIO,
                comment="Breakout short",
            )

        return None
