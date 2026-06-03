import MetaTrader5 as mt5
import pandas as pd
from strategytester5.trade_classes.Trade import CTrade
from datetime import datetime, timezone
from ta.trend import sma_indicator

from mt5_connect import connect_mt5

connect_mt5()

SYMBOL = "EURUSD"
TIMEFRAME = mt5.TIMEFRAME_H1
MAGIC_NUMBER = 10001
SLIPPAGE = 100

m_trade = CTrade(magic_number=MAGIC_NUMBER,
                 filling_type_symbol=SYMBOL,
                 deviation_points=SLIPPAGE,
                 terminal=mt5
                 )

def pos_exists(symbol: str, magic_number: int, pos_type: int) -> bool:

    positions = mt5.positions_get()
    if positions is None:
        return False

    for pos in positions:
        if pos.symbol == symbol and pos.magic == magic_number and pos.type == pos_type:
            return True

    return False


def main():

    WINDOW = 200

    rates = mt5.copy_rates_from_pos(SYMBOL, TIMEFRAME, 0, WINDOW)

    if rates is None or len(rates) < WINDOW:
        return

    rates_df = pd.DataFrame(rates)
    close = rates_df['close']

    sma_200 = sma_indicator(close=close, window=WINDOW)
    current_sma = sma_200.iloc[-1] # final value

    tick = mt5.symbol_info_tick(SYMBOL)
    if tick is None:
        return

    current_close = close.iloc[-1]
    prev_close = close.iloc[-2]

    long_signal = current_close > current_sma and prev_close < current_sma
    short_signal = current_close < current_sma and prev_close > current_sma

    symbol_info = mt5.symbol_info(SYMBOL)
    volume = symbol_info.volume_min

    if short_signal: #short signal
        if not pos_exists(SYMBOL, MAGIC_NUMBER, mt5.POSITION_TYPE_SELL):
            m_trade.sell(volume=volume, symbol=SYMBOL, price=tick.bid, comment="SMA200 short")

    if long_signal: #long signal
        if not pos_exists(SYMBOL, MAGIC_NUMBER, mt5.POSITION_TYPE_BUY):
            m_trade.buy(volume=volume, symbol=SYMBOL, price=tick.ask, comment="SMA200 long")


while True:
    main()












