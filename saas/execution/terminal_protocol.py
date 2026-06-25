"""Constantes e protocolo compatível com helpers dos bots MT5."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


# Espelha MetaTrader5 trade constants
class TradeConstants:
    TRADE_ACTION_DEAL = 1
    TRADE_ACTION_PENDING = 5
    ORDER_TYPE_BUY = 0
    ORDER_TYPE_SELL = 1
    ORDER_TYPE_BUY_LIMIT = 2
    ORDER_TYPE_SELL_LIMIT = 3
    ORDER_TIME_GTC = 0
    ORDER_FILLING_FOK = 0
    ORDER_FILLING_IOC = 1
    ORDER_FILLING_RETURN = 2
    TRADE_RETCODE_DONE = 10009
    TIMEFRAME_M15 = 15
    TIMEFRAME_H1 = 16385


@runtime_checkable
class TradingTerminal(Protocol):
    """Interface mínima usada por didi/breakout/orb/smc helpers e CTrade."""

    # Trade constants (implementações devem expor)
    TRADE_ACTION_DEAL: int
    TRADE_ACTION_PENDING: int
    ORDER_TYPE_BUY: int
    ORDER_TYPE_SELL: int
    ORDER_TYPE_BUY_LIMIT: int
    ORDER_TYPE_SELL_LIMIT: int
    ORDER_TIME_GTC: int
    ORDER_FILLING_RETURN: int
    TRADE_RETCODE_DONE: int
    TIMEFRAME_M15: int
    TIMEFRAME_H1: int

    def copy_rates_from_pos(
        self, symbol: str, timeframe: int, start_pos: int, count: int
    ) -> Any: ...

    def positions_get(self, symbol: str | None = None, group: str | None = None) -> Any: ...

    def orders_get(self, symbol: str | None = None, group: str | None = None) -> Any: ...

    def symbol_info(self, symbol: str) -> Any: ...

    def symbol_info_tick(self, symbol: str) -> Any: ...

    def symbol_select(self, symbol: str, enable: bool) -> bool: ...

    def account_info(self) -> Any: ...

    def order_send(self, request: dict) -> Any: ...

    def order_calc_profit(
        self,
        action: int,
        symbol: str,
        volume: float,
        price_open: float,
        price_close: float,
    ) -> float: ...

    def last_error(self) -> tuple[int, str]: ...

    def history_deals_get(self, date_from: Any, date_to: Any) -> Any: ...

    def shutdown(self) -> None: ...
