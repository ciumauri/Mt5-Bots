import os
import MetaTrader5 as mt5
import time
from datetime import datetime, timezone, timedelta
import pytz
import pandas as pd

from mt5_connect import connect_mt5

connect_mt5()

"""
def symbol_exists(symbol: str) -> bool:
    \"""Check if a symbol exists in MetaTrader5

    Args:
        symbol (str): symbol to check

    Returns:
        bool: True if symbol exists else False
    \"""

    symbols_info = mt5.symbols_get()
    if symbols_info is None:
        return False

    symbol_names = [s_info.name for s_info in symbols_info]

    return symbol in symbol_names


def main():

    symbol = "BTCUSD019209"

    if not symbol_exists(symbol):
        raise RuntimeError(f"Symbol {symbol} does not exist in MetaTrader5")

    if not mt5.symbol_select(symbol, True):
        print(f"Failed to add {symbol} to the MarketWatch. Error = {mt5.last_error()}")
        return

    tick_info = mt5.symbol_info_tick(symbol)
    if tick_info is None:
        print(f"Failed to get tick info for {symbol}. Error = {mt5.last_error()}")
        return

    print(f"Time: {datetime.fromtimestamp(tick_info.time, tz=timezone.utc)} Ask: {tick_info.ask} Bid: {tick_info.bid}")

while True:
    main()
    time.sleep(1)
"""
"""
ORDER_TYPE_MAP = {
    mt5.ORDER_TYPE_BUY: "Market Buy order",
    mt5.ORDER_TYPE_SELL: "Market Sell order",
    mt5.ORDER_TYPE_BUY_LIMIT: "Buy Limit pending order",
    mt5.ORDER_TYPE_SELL_LIMIT: "Sell Limit pending order",
    mt5.ORDER_TYPE_BUY_STOP: "Buy Stop pending order",
    mt5.ORDER_TYPE_SELL_STOP: "Sell Stop pending order"
}

print("Total orders in MetaTrader5: ", mt5.orders_total())
orders_info = mt5.orders_get()

for order in orders_info:
    order_dict = order._asdict()

    type = order_dict["type"]
    order_dict["type"] = ORDER_TYPE_MAP[type]

    print("--------- ORDER ---------")
    for key, value in order_dict.items():
        print(f"{key} = {value}")
"""

timezone = pytz.timezone("Etc/UTC")
start_time = datetime(2026, 4, 8, 12, 10, tzinfo=timezone)
end_time = datetime.now(tz=timezone)

deals = mt5.history_deals_get(start_time, end_time)
if deals is None:
    print(f"Failed to get deals. Error = {mt5.last_error()}")
else:
    print(f"Deals between {start_time} and {end_time} total = ({len(deals)})")
    print(deals)


mt5.shutdown()
