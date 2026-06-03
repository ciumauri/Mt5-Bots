import MetaTrader5 as mt5
import ta.trend as trend_indicators
import pandas as pd
import mplfinance as mpf

from mt5_connect import connect_mt5

connect_mt5()


symbol = "EURUSD"
tf = mt5.TIMEFRAME_H1


rates = mt5.copy_rates_from_pos(symbol, tf, 0, 1000)
rates_df = pd.DataFrame(rates)
rates_df["time"] = pd.to_datetime(rates_df["time"], unit="s", utc=True)

close = rates_df["close"]
sma_50 = trend_indicators.sma_indicator(close=close, window=50)
sma_20 = trend_indicators.sma_indicator(close=close, window=20)

rates_df["SMA50"] = sma_50
rates_df["SMA20"] = sma_20

rates_df.dropna(subset=["SMA50", "SMA20"], inplace=True)
rates_df.set_index("time", inplace=True)

plots = [
    mpf.make_addplot(rates_df["SMA50"], color="red"),
    mpf.make_addplot(rates_df["SMA20"], color="blue"),
]

mpf.plot(
    rates_df,
    type="candle",
    title=f"{symbol} Chart",
    style="charles",
    addplot=plots,
)

print(sma_50)