import MetaTrader5 as mt5
import pandas as pd
from strategytester5.trade_classes.Trade import CTrade
from strategytester5.tester import StrategyTester
from strategytester5.MQL5.functions import PeriodSeconds
from ta.trend import sma_indicator
import logging

from mt5_connect import connect_mt5

connect_mt5()

SYMBOL = "EURUSD"
TIMEFRAME = mt5.TIMEFRAME_H1
MAGIC_NUMBER = 10001
SLIPPAGE = 100

tester_config = {
    "bot_name": "Trend Following Bot",
    "symbols": [SYMBOL],
    "timeframe": "H1",
    "start_date": "01.01.2026",
    "end_date": "01.03.2026 00:00",
    "modelling": "1 minute OHLC",
    "leverage": "1:100",
    "deposit": 1000
}

tester = StrategyTester(
    tester_config=tester_config,
    mt5_instance=mt5,
    logging_level=logging.DEBUG,
)

simulated_mt5 = tester.simulated_mt5

m_trade = CTrade(magic_number=MAGIC_NUMBER,
                 filling_type_symbol=SYMBOL,
                 deviation_points=SLIPPAGE,
                 terminal=simulated_mt5
                 )

def pos_exists(symbol: str, magic_number: int, pos_type: int) -> bool:

    positions = simulated_mt5.positions_get()
    if positions is None:
        return False

    for pos in positions:
        if pos.symbol == symbol and pos.magic == magic_number and pos.type == pos_type:
            return True

    return False

def close_by_type(symbol: str, magic_number: int, pos_type: int):

    positions = simulated_mt5.positions_get()
    if positions is None:
        return

    for pos in positions:
        if pos.symbol == symbol and pos.magic == magic_number and pos.type == pos_type:
            m_trade.position_close(pos.ticket, SLIPPAGE)

def is_new_bar(tf: int, current_time_seconds: int) -> bool:

    tf_seconds = PeriodSeconds(tf)
    return current_time_seconds % tf_seconds == 0

def main():

    WINDOW = 200
    sma_200 = None
    close = []

    tick = simulated_mt5.symbol_info_tick(SYMBOL)
    if tick is None:
        return

    if is_new_bar(TIMEFRAME, tick.time):

        rates = simulated_mt5.copy_rates_from_pos(SYMBOL, TIMEFRAME, 0, WINDOW)
        if rates is None or len(rates) < WINDOW:
            return

        rates_df = pd.DataFrame(rates)
        close = rates_df['close']

        sma_200 = sma_indicator(close=close, window=WINDOW)

    if sma_200 is None or len(close)==0:
        return

    current_sma = sma_200.iloc[-1] # final value
    current_close = close.iloc[-1]
    prev_close = close.iloc[-2]

    long_signal = current_close > current_sma and prev_close < current_sma
    short_signal = current_close < current_sma and prev_close > current_sma

    symbol_info = simulated_mt5.symbol_info(SYMBOL)
    volume = symbol_info.volume_min

    if short_signal: #short signal
        if not pos_exists(SYMBOL, MAGIC_NUMBER, simulated_mt5.POSITION_TYPE_SELL):
            m_trade.sell(volume=volume, symbol=SYMBOL, price=tick.bid, comment="SMA200 short")
            close_by_type(SYMBOL, MAGIC_NUMBER, simulated_mt5.POSITION_TYPE_BUY)

    if long_signal: #long signal
        if not pos_exists(SYMBOL, MAGIC_NUMBER, simulated_mt5.POSITION_TYPE_BUY):
            m_trade.buy(volume=volume, symbol=SYMBOL, price=tick.ask, comment="SMA200 long")
            close_by_type(SYMBOL, MAGIC_NUMBER, simulated_mt5.POSITION_TYPE_SELL)


tester.run(main)












