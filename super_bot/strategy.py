"""
Super Bot v1.2 — estratégia exclusiva.

Lógica:
  1. Filtro de tendência (H4): preço acima/abaixo da SMA200
  2. Entrada (H1): mean reversion nas Bollinger Bands, só a favor da tendência
  3. Confirmação: barra anterior perfura a banda, fechamento atual volta para dentro
  4. Filtros: distância mín/máx até bb_mid, RSI de pullback
  5. SL/TP com R:R 1:RR_RATIO (arrisca delta/RR, ganha delta até bb_mid)
"""

from dataclasses import dataclass

import pandas as pd
from ta.momentum import rsi
from ta.trend import sma_indicator
from ta.volatility import BollingerBands

from super_bot import config


@dataclass
class Signal:
    symbol: str
    direction: str  # "buy" | "sell"
    entry: float
    sl: float
    tp: float
    comment: str


class SuperBotStrategy:
    def __init__(self, terminal):
        self.terminal = terminal
        self._last_bar: dict[str, int] = {}

    def analyze(self, symbol: str) -> Signal | None:
        tick = self.terminal.symbol_info_tick(symbol)
        if tick is None:
            return None

        bars_needed = max(config.BB_WINDOW, config.RSI_PERIOD) + 5
        entry_df = self._entry_df(symbol, bars_needed)
        if entry_df is None or len(entry_df) < bars_needed:
            return None

        bar_time = int(entry_df["time"].iloc[-1])
        if self._last_bar.get(symbol) == bar_time:
            return None

        trend = self._trend_bias(symbol)
        if trend == 0:
            self._last_bar[symbol] = bar_time
            return None

        close = entry_df["close"]
        bands = BollingerBands(close, window=config.BB_WINDOW, window_dev=config.BB_DEVIATION)
        bb_high = bands.bollinger_hband()
        bb_low = bands.bollinger_lband()
        bb_mid = bands.bollinger_mavg().iloc[-1]

        prev_high = entry_df["high"].iloc[-2]
        prev_low = entry_df["low"].iloc[-2]
        curr_close = entry_df["close"].iloc[-1]
        prev_bb_high = bb_high.iloc[-2]
        prev_bb_low = bb_low.iloc[-2]
        curr_bb_high = bb_high.iloc[-1]
        curr_bb_low = bb_low.iloc[-1]

        rsi_val = None
        if config.USE_RSI_FILTER:
            rsi_val = rsi(close, window=config.RSI_PERIOD).iloc[-1]

        signal = None

        if trend > 0 and self._long_setup(prev_low, prev_bb_low, curr_close, curr_bb_low, rsi_val):
            entry = tick.ask
            delta = bb_mid - entry
            if self._delta_ok(symbol, delta):
                signal = Signal(
                    symbol=symbol,
                    direction="buy",
                    entry=entry,
                    sl=entry - delta / config.RR_RATIO,
                    tp=bb_mid,
                    comment="SuperBot long MR+trend",
                )

        elif trend < 0 and self._short_setup(prev_high, prev_bb_high, curr_close, curr_bb_high, rsi_val):
            entry = tick.bid
            delta = entry - bb_mid
            if self._delta_ok(symbol, delta):
                signal = Signal(
                    symbol=symbol,
                    direction="sell",
                    entry=entry,
                    sl=entry + delta / config.RR_RATIO,
                    tp=bb_mid,
                    comment="SuperBot short MR+trend",
                )

        self._last_bar[symbol] = bar_time
        return signal

    def _long_setup(
        self, prev_low, prev_bb_low, curr_close, curr_bb_low, rsi_val
    ) -> bool:
        pierced = prev_low < prev_bb_low
        if config.REQUIRE_BAND_REENTRY:
            pierced = pierced and curr_close > curr_bb_low
        else:
            pierced = pierced or curr_close < curr_bb_low
        if not pierced:
            return False
        if config.USE_RSI_FILTER and rsi_val is not None and rsi_val >= config.RSI_LONG_MAX:
            return False
        return True

    def _short_setup(
        self, prev_high, prev_bb_high, curr_close, curr_bb_high, rsi_val
    ) -> bool:
        pierced = prev_high > prev_bb_high
        if config.REQUIRE_BAND_REENTRY:
            pierced = pierced and curr_close < curr_bb_high
        else:
            pierced = pierced or curr_close > curr_bb_high
        if not pierced:
            return False
        if config.USE_RSI_FILTER and rsi_val is not None and rsi_val <= config.RSI_SHORT_MIN:
            return False
        return True

    def _delta_ok(self, symbol: str, delta: float) -> bool:
        if delta <= 0:
            return False
        from super_bot.helpers import pip_size

        pip = pip_size(self.terminal, symbol)
        pips = delta / pip
        return config.MIN_TP_PIPS <= pips <= config.MAX_TP_PIPS

    def _trend_bias(self, symbol: str) -> int:
        from super_bot.helpers import get_rates

        df = get_rates(self.terminal, symbol, config.TIMEFRAME_TREND, config.SMA_TREND_WINDOW)
        if df is None:
            return 0

        sma = sma_indicator(df["close"], window=config.SMA_TREND_WINDOW).iloc[-1]
        price = df["close"].iloc[-1]

        if price > sma:
            return 1
        if price < sma:
            return -1
        return 0

    def _entry_df(self, symbol: str, count: int) -> pd.DataFrame | None:
        from super_bot.helpers import get_rates

        return get_rates(self.terminal, symbol, config.TIMEFRAME_ENTRY, count)
