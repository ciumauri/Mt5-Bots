"""
Agulhada do Didi v1.4 — entrada estrita (compressão + buraco da agulha).
"""

from dataclasses import dataclass

import pandas as pd
from ta.trend import adx, sma_indicator
from ta.volatility import average_true_range

from didi_bot import config


@dataclass
class Signal:
    symbol: str
    direction: str
    entry: float
    sl: float
    tp: float
    comment: str


class DidiAgulhadaStrategy:
    def __init__(self, terminal):
        self.terminal = terminal
        self._last_bar: dict[str, int] = {}

    def analyze(self, symbol: str) -> Signal | None:
        tick = self.terminal.symbol_info_tick(symbol)
        if tick is None:
            return None

        adx_bars = config.ADX_PERIOD * 3 + 5 if config.USE_ADX_FILTER else 0
        bars_needed = (
            max(config.SMA_SLOW, config.ATR_PERIOD, adx_bars)
            + config.COMPRESSION_BARS
            + config.CROSS_LOOKBACK
            + 5
        )
        df = self._rates(symbol, bars_needed)
        if df is None:
            return None

        bar_time = int(df["time"].iloc[-1])
        if self._last_bar.get(symbol) == bar_time:
            return None

        fast_line, slow_line, sma_fast, sma_mid, sma_slow = self._didi_lines(df)
        cross = self._cross_direction(fast_line, slow_line)
        if cross is None:
            self._last_bar[symbol] = bar_time
            return None

        direction, trigger_idx = cross

        if not self._was_compressed(symbol, sma_fast, sma_mid, sma_slow):
            self._last_bar[symbol] = bar_time
            return None

        if not self._mas_in_trigger_candle(df, sma_fast, sma_mid, sma_slow, trigger_idx):
            self._last_bar[symbol] = bar_time
            return None

        if config.USE_ADX_FILTER:
            adx_val = adx(
                df["high"], df["low"], df["close"], window=config.ADX_PERIOD
            ).iloc[-1]
            if pd.isna(adx_val) or adx_val < config.ADX_MIN:
                self._last_bar[symbol] = bar_time
                return None

        atr = average_true_range(
            df["high"], df["low"], df["close"], window=config.ATR_PERIOD
        ).iloc[-1]
        sl_dist = atr * config.ATR_SL_MULT
        if sl_dist <= 0:
            self._last_bar[symbol] = bar_time
            return None

        if direction == "buy":
            entry = tick.ask
            sl = entry - sl_dist
            tp = entry + sl_dist * config.RR_RATIO
            comment = "Didi v1.4 compra"
        else:
            entry = tick.bid
            sl = entry + sl_dist
            tp = entry - sl_dist * config.RR_RATIO
            comment = "Didi v1.4 venda"

        self._last_bar[symbol] = bar_time
        return Signal(
            symbol=symbol,
            direction=direction,
            entry=entry,
            sl=sl,
            tp=tp,
            comment=comment,
        )

    @staticmethod
    def _didi_lines(df: pd.DataFrame):
        close = df["close"]
        sma_fast = sma_indicator(close, window=config.SMA_FAST)
        sma_mid = sma_indicator(close, window=config.SMA_MID)
        sma_slow = sma_indicator(close, window=config.SMA_SLOW)
        fast_line = sma_fast - sma_mid
        slow_line = sma_slow - sma_mid
        return fast_line, slow_line, sma_fast, sma_mid, sma_slow

    def _cross_direction(
        self, fast_line: pd.Series, slow_line: pd.Series
    ) -> tuple[str, int] | None:
        for offset in range(-config.CROSS_LOOKBACK, 0):
            f_prev, f_curr = fast_line.iloc[offset - 1], fast_line.iloc[offset]
            s_prev, s_curr = slow_line.iloc[offset - 1], slow_line.iloc[offset]

            if f_prev <= 0 < f_curr and s_prev >= 0 > s_curr:
                return "buy", offset
            if f_prev >= 0 > f_curr and s_prev <= 0 < s_curr:
                return "sell", offset
        return None

    def _mas_in_trigger_candle(
        self,
        df: pd.DataFrame,
        sma_fast: pd.Series,
        sma_mid: pd.Series,
        sma_slow: pd.Series,
        bar_idx: int,
    ) -> bool:
        if not config.REQUIRE_MAS_IN_CANDLE:
            return True

        low = df["low"].iloc[bar_idx]
        high = df["high"].iloc[bar_idx]
        for series in (sma_fast, sma_mid, sma_slow):
            val = series.iloc[bar_idx]
            if pd.isna(val) or val < low or val > high:
                return False
        return True

    def _was_compressed(
        self, symbol: str, sma_fast: pd.Series, sma_mid: pd.Series, sma_slow: pd.Series
    ) -> bool:
        from didi_bot.helpers import pip_size

        pip = pip_size(self.terminal, symbol)
        start = -(config.COMPRESSION_BARS + 1)
        end = -1

        for i in range(start, end):
            spread = max(
                sma_fast.iloc[i], sma_mid.iloc[i], sma_slow.iloc[i]
            ) - min(sma_fast.iloc[i], sma_mid.iloc[i], sma_slow.iloc[i])
            if spread / pip > config.COMPRESSION_MAX_PIPS:
                return False
        return True

    def _rates(self, symbol: str, count: int) -> pd.DataFrame | None:
        from didi_bot.helpers import get_rates

        return get_rates(self.terminal, symbol, config.TIMEFRAME, count)
