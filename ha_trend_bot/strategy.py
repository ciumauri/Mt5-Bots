from dataclasses import dataclass

import numpy as np
import pandas as pd

from ha_trend_bot import config
from ha_trend_bot.helpers import get_rates, macro_trend, wick_tolerance


@dataclass
class Signal:
    symbol: str
    direction: str
    entry: float
    sl: float
    tp: float
    comment: str
    ha_color: str


def compute_heiken_ashi(df: pd.DataFrame) -> pd.DataFrame:
    """Calcula OHLC Heiken Ashi a partir de velas reais."""
    ha_close = (df["open"] + df["high"] + df["low"] + df["close"]) / 4.0
    ha_open = np.zeros(len(df), dtype=float)
    ha_open[0] = (float(df["open"].iloc[0]) + float(df["close"].iloc[0])) / 2.0

    for i in range(1, len(df)):
        ha_open[i] = (ha_open[i - 1] + float(ha_close.iloc[i - 1])) / 2.0

    ha_high = np.maximum(df["high"].astype(float), np.maximum(ha_open, ha_close.to_numpy()))
    ha_low = np.minimum(df["low"].astype(float), np.minimum(ha_open, ha_close.to_numpy()))

    out = df.copy()
    out["ha_open"] = ha_open
    out["ha_high"] = ha_high
    out["ha_low"] = ha_low
    out["ha_close"] = ha_close.to_numpy()
    return out


class HATrendStrategy:
    def __init__(self, terminal):
        self.terminal = terminal
        self._last_bar: dict[str, int] = {}
        self._last_scan: dict[str, str] = {}

    def last_scan(self, symbol: str) -> str:
        return self._last_scan.get(symbol, "aguardando")

    @staticmethod
    def _sl_tp_from_percent(direction: str, price: float) -> tuple[float, float]:
        sl_pct = config.PERCENT_SL / 100.0
        tp_pct = config.PERCENT_TP / 100.0
        if direction == "buy":
            return price * (1.0 - sl_pct), price * (1.0 + tp_pct)
        return price * (1.0 + sl_pct), price * (1.0 - tp_pct)

    def analyze(self, symbol: str) -> Signal | None:
        tick = self.terminal.symbol_info_tick(symbol)
        if tick is None:
            return None

        df = get_rates(self.terminal, symbol, config.TIMEFRAME, config.HA_LOOKBACK)
        if df is None or len(df) < 3:
            return None

        bar_time = int(df["time"].iloc[-1])
        if self._last_bar.get(symbol) == bar_time:
            return None
        self._last_bar[symbol] = bar_time

        ha = compute_heiken_ashi(df)
        candle = ha.iloc[-1]
        ha_o = float(candle["ha_open"])
        ha_h = float(candle["ha_high"])
        ha_l = float(candle["ha_low"])
        ha_c = float(candle["ha_close"])
        tol = wick_tolerance(self.terminal, symbol)

        alta_forte = (ha_c > ha_o) and abs(ha_l - ha_o) <= tol
        baixa_forte = (ha_c < ha_o) and abs(ha_h - ha_o) <= tol
        trend = macro_trend(self.terminal, symbol)

        if alta_forte:
            if trend == "BEARISH":
                self._last_scan[symbol] = "verde_bloqueado_ema"
                return None
            self._last_scan[symbol] = "verde_sem_pavio"
            entry = float(tick.ask)
            sl, tp = self._sl_tp_from_percent("buy", entry)
            return Signal(
                symbol=symbol,
                direction="buy",
                entry=entry,
                sl=sl,
                tp=tp,
                comment="HA|BUY",
                ha_color="verde",
            )

        if baixa_forte:
            if trend == "BULLISH":
                self._last_scan[symbol] = "vermelho_bloqueado_ema"
                return None
            self._last_scan[symbol] = "vermelho_sem_pavio"
            entry = float(tick.bid)
            sl, tp = self._sl_tp_from_percent("sell", entry)
            return Signal(
                symbol=symbol,
                direction="sell",
                entry=entry,
                sl=sl,
                tp=tp,
                comment="HA|SELL",
                ha_color="vermelho",
            )

        if ha_c > ha_o:
            self._last_scan[symbol] = "verde_com_pavio"
        elif ha_c < ha_o:
            self._last_scan[symbol] = "vermelho_com_pavio"
        else:
            self._last_scan[symbol] = "doji"
        return None
