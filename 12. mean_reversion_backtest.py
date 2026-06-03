import MetaTrader5 as mt5
import pandas as pd
from ta.volatility import BollingerBands
from strategytester5.MQL5.functions import PeriodSeconds
from strategytester5.trade_classes.Trade import CTrade
from strategytester5.tester import StrategyTester
import logging

from mt5_connect import connect_mt5

connect_mt5()

SYMBOL = "EURUSD"
TIMEFRAME = mt5.TIMEFRAME_H1
MAGIC_NUMBER = 2026
SLIPPAGE = 100


tester_config = {
    "bot_name": "Mean Reversion Bot",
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
    logging_level=logging.CRITICAL,
)

mt5 = tester.simulated_mt5

m_trade = CTrade(
    magic_number=MAGIC_NUMBER,
    deviation_points=SLIPPAGE,
    filling_type_symbol=SYMBOL,
    terminal=mt5
)

def pos_exists(symbol: str, magic: int, pos_type: int) -> bool:

    positions = mt5.positions_get()
    if positions is None:
        return False

    for pos in positions:
        if pos.type == pos_type and pos.magic == magic and pos.symbol == symbol:
            return True

    return False


def is_new_bar(tf: int, current_time_seconds: int) -> bool:

    tf_seconds = PeriodSeconds(tf)
    return current_time_seconds % tf_seconds == 0


rates_df = None
WINDOW = 20
DEVIATION = 2
current_bb_high = 0
current_bb_low = 0
current_bb_mid = 0
RR_RATIO = 3

def main():

    ticks = mt5.symbol_info_tick(SYMBOL)
    if ticks is None:
        return

    global rates_df, current_bb_high, current_bb_low, current_bb_mid

    if is_new_bar(tf=TIMEFRAME, current_time_seconds=ticks.time):

        rates = mt5.copy_rates_from_pos(SYMBOL, TIMEFRAME, 0, WINDOW)
        rates_df = pd.DataFrame(rates)

        close = rates_df["close"]
        b_bands = BollingerBands(close, window=WINDOW, window_dev=DEVIATION)

        bb_high_values = b_bands.bollinger_hband()
        bb_low_values = b_bands.bollinger_lband()
        bb_mid_values = b_bands.bollinger_mavg()

        current_bb_high = bb_high_values.iloc[-1]
        current_bb_low = bb_low_values.iloc[-1]
        current_bb_mid = bb_mid_values.iloc[-1]


    if rates_df is None or len(rates_df) < WINDOW:
        print(f"Failed to get {WINDOW} from {SYMBOL} on {TIMEFRAME}")
        return

    current_low = rates_df["low"].iloc[-1]
    current_high = rates_df["high"].iloc[-1]

    volume = 0.01

    # Mean reversion strategy
    if current_high > current_bb_high: # short signal
        if not pos_exists(SYMBOL, MAGIC_NUMBER, mt5.POSITION_TYPE_SELL):

            entry = ticks.bid
            delta = entry - current_bb_mid

            m_trade.sell(volume=volume,
                         symbol=SYMBOL,
                         price=entry,
                         sl=entry+delta*RR_RATIO,
                         tp=current_bb_mid
                         )

    if current_low < current_bb_low: # long signal
        if not pos_exists(SYMBOL, MAGIC_NUMBER, mt5.POSITION_TYPE_BUY):

            entry = ticks.ask
            delta = current_bb_mid - entry

            m_trade.buy(volume=volume,
                        symbol=SYMBOL,
                        price=entry,
                        sl=entry-delta*RR_RATIO,
                        tp=current_bb_mid
                        )

tester.run(main)













