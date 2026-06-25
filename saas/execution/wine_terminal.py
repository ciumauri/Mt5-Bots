"""Terminal Wine/MT5 local — desenvolvimento e fallback."""

from __future__ import annotations

from typing import Any

from execution.terminal_protocol import TradeConstants


class WineTerminal(TradeConstants):
    """Delega ao módulo MetaTrader5 (Wine)."""

    def __init__(self, mt5_module: Any):
        self._mt5 = mt5_module

    def __getattr__(self, name: str) -> Any:
        return getattr(self._mt5, name)

    def copy_rates_from_pos(self, symbol, timeframe, start_pos, count):
        return self._mt5.copy_rates_from_pos(symbol, timeframe, start_pos, count)

    def positions_get(self, symbol=None, group=None):
        if symbol:
            return self._mt5.positions_get(symbol=symbol)
        return self._mt5.positions_get()

    def orders_get(self, symbol=None, group=None):
        if symbol:
            return self._mt5.orders_get(symbol=symbol)
        return self._mt5.orders_get()

    def symbol_info(self, symbol):
        return self._mt5.symbol_info(symbol)

    def symbol_info_tick(self, symbol):
        return self._mt5.symbol_info_tick(symbol)

    def symbol_select(self, symbol, enable):
        return self._mt5.symbol_select(symbol, enable)

    def account_info(self):
        return self._mt5.account_info()

    def order_send(self, request):
        return self._mt5.order_send(request)

    def order_calc_profit(self, action, symbol, volume, price_open, price_close):
        return self._mt5.order_calc_profit(action, symbol, volume, price_open, price_close)

    def last_error(self):
        return self._mt5.last_error()

    def history_deals_get(self, date_from, date_to):
        return self._mt5.history_deals_get(date_from, date_to)

    def shutdown(self):
        return self._mt5.shutdown()
