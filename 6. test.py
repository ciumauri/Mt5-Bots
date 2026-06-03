import MetaTrader5 as mt5
from strategytester5.trade_classes import Trade
from strategytester5.trade_classes.SymbolInfo import CSymbolInfo
from datetime import datetime, timezone
import pandas as pd

from mt5_connect import connect_mt5

connect_mt5()

symbol = "BTCUSD"
slippage = 100
MAGIC_NUMBER = 10001

m_trade = Trade.CTrade(terminal=mt5,
                       filling_type_symbol=symbol,
                       deviation_points=slippage,
                       magic_number=MAGIC_NUMBER
                    )
"""
tick = mt5.symbol_info_tick(symbol)
if tick is None:
    raise RuntimeError(f"Failed to get the latest tick from the market. Error = {mt5.last_error()}")


def close_all_positions():

    positions = mt5.positions_get()
    if positions is None:
        return

    for pos in positions:
        m_trade.position_close(pos.ticket, 10)

def delete_pending_orders():
    orders = mt5.orders_get()
    if orders is None:
        return

    for order in orders:
        m_trade.order_delete(order.ticket)

def break_even(threshold: int=10000):

    positions = mt5.positions_get()
    if positions is None:
        return

    for pos in positions:
        s = pos.symbol

        s_tick = mt5.symbol_info_tick(s)

        if s_tick is None:
            continue

        s_info = mt5.symbol_info(s)
        if s_info is None:
            continue

        opening_price = pos.price_open

        if pos.type == mt5.POSITION_TYPE_BUY:
            if s_tick.ask > opening_price + threshold * s_info.point:
                m_trade.position_modify(pos.ticket, sl=opening_price, tp=pos.tp)

        elif pos.type == mt5.POSITION_TYPE_SELL:
            if s_tick.bid < opening_price - threshold * s_info.point:
                m_trade.position_modify(pos.ticket, sl=opening_price, tp=pos.tp)


while True:
    break_even()
"""
"""
symbol_info = mt5.symbol_info(symbol)

if symbol_info is not None:
    s_info_obj = CSymbolInfo(symbol, terminal=mt5)

    s_info_obj.print_all()

"""

start_date = datetime(2026, 1, 1, tzinfo=timezone.utc)
end_date = datetime(2026, 1, 31, tzinfo=timezone.utc)

# rates = mt5.copy_rates_range("EURUSD", mt5.TIMEFRAME_H1, start_date, end_date)

rates = mt5.copy_rates_from_pos("EURUSD", mt5.TIMEFRAME_M1, 0, 10000)

if rates is not None:
    df = pd.DataFrame(rates)
    print(df.head(10))
else:
    print("No data")



mt5.shutdown()
