"""Terminal MetaApi — produção cloud (piloto breakout_gold)."""

from __future__ import annotations

import asyncio
from collections import namedtuple
from datetime import datetime
from typing import Any

from execution.terminal_protocol import TradeConstants

# Named tuples compatíveis com atributos MT5
SymbolInfo = namedtuple(
    "SymbolInfo",
    [
        "name",
        "visible",
        "point",
        "trade_tick_size",
        "volume_min",
        "volume_max",
        "volume_step",
        "trade_contract_size",
    ],
)
Tick = namedtuple("Tick", ["bid", "ask", "time"])
AccountInfo = namedtuple(
    "AccountInfo",
    ["login", "balance", "equity", "trade_mode", "trade_allowed"],
)
OrderResult = namedtuple("OrderResult", ["retcode", "order", "deal", "comment"])


class MetaApiTerminal(TradeConstants):
    """Adaptador MetaApi → interface TradingTerminal."""

    def __init__(self, account_id: str, token: str, *, region: str = "new-york"):
        self.account_id = account_id
        self.token = token
        self.region = region
        self._api: Any = None
        self._account: Any = None
        self._connection: Any = None
        self._last_err: tuple[int, str] = (0, "")
        self._connected = False

    async def connect(self) -> None:
        from metaapi_cloud_sdk import MetaApi

        self._api = MetaApi(self.token, {"region": self.region})
        self._account = await self._api.metatrader_account_api.get_account(self.account_id)
        if self._account.state != "DEPLOYED":
            await self._account.deploy()
        await self._account.wait_connected()
        self._connection = self._account.get_rpc_connection()
        await self._connection.connect()
        await self._connection.wait_synchronized()
        self._connected = True

    def _run(self, coro):
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                import concurrent.futures

                with concurrent.futures.ThreadPoolExecutor() as pool:
                    return pool.submit(asyncio.run, coro).result()
            return loop.run_until_complete(coro)
        except RuntimeError:
            return asyncio.run(coro)

    def ensure_connected(self) -> None:
        if not self._connected:
            self._run(self.connect())

    def copy_rates_from_pos(self, symbol, timeframe, start_pos, count):
        self.ensure_connected()
        tf_map = {self.TIMEFRAME_M15: "15m", self.TIMEFRAME_H1: "1h"}
        tf = tf_map.get(timeframe, "1h")

        async def _fetch():
            candles = await self._account.get_historical_candles(symbol, tf, limit=count)
            import numpy as np

            dtype = [
                ("time", "i8"),
                ("open", "f8"),
                ("high", "f8"),
                ("low", "f8"),
                ("close", "f8"),
                ("tick_volume", "i8"),
                ("spread", "i4"),
                ("real_volume", "i8"),
            ]
            rows = []
            for c in candles or []:
                t = int(datetime.fromisoformat(c["time"].replace("Z", "+00:00")).timestamp())
                rows.append((t, c["open"], c["high"], c["low"], c["close"], c.get("volume", 0), 0, 0))
            if not rows:
                return None
            return np.array(rows, dtype=dtype)

        try:
            return self._run(_fetch())
        except Exception as exc:
            self._last_err = (1, str(exc))
            return None

    def positions_get(self, symbol=None, group=None):
        self.ensure_connected()

        async def _fetch():
            positions = await self._connection.get_positions()
            if symbol:
                positions = [p for p in positions if p.get("symbol") == symbol]
            return tuple(_position_to_mt5(p) for p in positions)

        try:
            return self._run(_fetch())
        except Exception as exc:
            self._last_err = (1, str(exc))
            return ()

    def orders_get(self, symbol=None, group=None):
        self.ensure_connected()

        async def _fetch():
            orders = await self._connection.get_orders()
            if symbol:
                orders = [o for o in orders if o.get("symbol") == symbol]
            return tuple(_order_to_mt5(o) for o in orders)

        try:
            return self._run(_fetch())
        except Exception as exc:
            self._last_err = (1, str(exc))
            return ()

    def symbol_info(self, symbol):
        self.ensure_connected()

        async def _fetch():
            spec = await self._connection.get_symbol_specification(symbol)
            if not spec:
                return None
            return SymbolInfo(
                name=symbol,
                visible=True,
                point=10 ** -spec.get("digits", 5),
                trade_tick_size=spec.get("tickSize", 0.00001),
                volume_min=spec.get("minVolume", 0.01),
                volume_max=spec.get("maxVolume", 100),
                volume_step=spec.get("volumeStep", 0.01),
                trade_contract_size=spec.get("contractSize", 100000),
            )

        try:
            return self._run(_fetch())
        except Exception as exc:
            self._last_err = (1, str(exc))
            return None

    def symbol_info_tick(self, symbol):
        self.ensure_connected()

        async def _fetch():
            price = await self._connection.get_symbol_price(symbol)
            if not price:
                return None
            return Tick(bid=price.get("bid", 0), ask=price.get("ask", 0), time=0)

        try:
            return self._run(_fetch())
        except Exception as exc:
            self._last_err = (1, str(exc))
            return None

    def symbol_select(self, symbol, enable):
        return True

    def account_info(self):
        self.ensure_connected()

        async def _fetch():
            info = await self._connection.get_account_information()
            return AccountInfo(
                login=int(info.get("login", 0)),
                balance=float(info.get("balance", 0)),
                equity=float(info.get("equity", 0)),
                trade_mode=0,
                trade_allowed=True,
            )

        try:
            return self._run(_fetch())
        except Exception as exc:
            self._last_err = (1, str(exc))
            return None

    def order_send(self, request):
        if not self._connected:
            self._last_err = (1, "not connected")
            return OrderResult(self.TRADE_RETCODE_DONE + 1, 0, 0, "not connected")

        async def _send():
            action = request.get("action")
            if action == self.TRADE_ACTION_PENDING:
                result = await self._connection.create_limit_buy_order(
                    request["symbol"],
                    request["volume"],
                    request["price"],
                    stop_loss=request.get("sl"),
                    take_profit=request.get("tp"),
                    options={"comment": request.get("comment", ""), "magic": request.get("magic", 0)},
                ) if request.get("type") == self.ORDER_TYPE_BUY_LIMIT else await self._connection.create_limit_sell_order(
                    request["symbol"],
                    request["volume"],
                    request["price"],
                    stop_loss=request.get("sl"),
                    take_profit=request.get("tp"),
                    options={"comment": request.get("comment", ""), "magic": request.get("magic", 0)},
                )
            else:
                result = await self._connection.create_market_buy_order(
                    request["symbol"],
                    request["volume"],
                    stop_loss=request.get("sl"),
                    take_profit=request.get("tp"),
                    options={"comment": request.get("comment", ""), "magic": request.get("magic", 0)},
                ) if request.get("type") == self.ORDER_TYPE_BUY else await self._connection.create_market_sell_order(
                    request["symbol"],
                    request["volume"],
                    stop_loss=request.get("sl"),
                    take_profit=request.get("tp"),
                    options={"comment": request.get("comment", ""), "magic": request.get("magic", 0)},
                )
            return OrderResult(self.TRADE_RETCODE_DONE, result.get("orderId", 0), 0, "")

        try:
            return self._run(_send())
        except Exception as exc:
            self._last_err = (1, str(exc))
            return OrderResult(10006, 0, 0, str(exc))

    def order_calc_profit(self, action, symbol, volume, price_open, price_close):
        info = self.symbol_info(symbol)
        if not info:
            return 0.0
        diff = price_close - price_open
        if action == self.ORDER_TYPE_SELL:
            diff = -diff
        return diff * volume * info.trade_contract_size

    def last_error(self):
        return self._last_err

    def history_deals_get(self, date_from, date_to):
        self.ensure_connected()

        async def _fetch():
            deals = await self._connection.get_deals_by_time_range(
                date_from.isoformat() if hasattr(date_from, "isoformat") else str(date_from),
                date_to.isoformat() if hasattr(date_to, "isoformat") else str(date_to),
            )
            return tuple(_deal_to_mt5(d) for d in deals or [])

        try:
            return self._run(_fetch())
        except Exception as exc:
            self._last_err = (1, str(exc))
            return ()

    def shutdown(self):
        if self._connection:
            try:
                self._run(self._connection.close())
            except Exception:
                pass
        self._connected = False


def _position_to_mt5(p: dict) -> Any:
    Pos = namedtuple("Position", ["ticket", "symbol", "type", "volume", "magic", "comment", "sl", "tp"])
    return Pos(
        ticket=p.get("id", 0),
        symbol=p.get("symbol", ""),
        type=0 if p.get("type") == "POSITION_TYPE_BUY" else 1,
        volume=float(p.get("volume", 0)),
        magic=int(p.get("magic", 0)),
        comment=p.get("comment", ""),
        sl=float(p.get("stopLoss", 0) or 0),
        tp=float(p.get("takeProfit", 0) or 0),
    )


def _order_to_mt5(o: dict) -> Any:
    Ord = namedtuple("Order", ["ticket", "symbol", "type", "volume", "magic", "comment"])
    return Ord(
        ticket=o.get("id", 0),
        symbol=o.get("symbol", ""),
        type=0,
        volume=float(o.get("volume", 0)),
        magic=int(o.get("magic", 0)),
        comment=o.get("comment", ""),
    )


def _deal_to_mt5(d: dict) -> Any:
    Deal = namedtuple(
        "Deal",
        ["ticket", "position_id", "symbol", "type", "entry", "magic", "volume", "price", "profit", "time", "comment", "reason"],
    )
    return Deal(
        ticket=d.get("id", 0),
        position_id=d.get("positionId", d.get("id", 0)),
        symbol=d.get("symbol", ""),
        type=0 if "BUY" in str(d.get("type", "")) else 1,
        entry=0 if d.get("entryType") == "DEAL_ENTRY_IN" else 1,
        magic=int(d.get("magic", 0)),
        volume=float(d.get("volume", 0)),
        price=float(d.get("price", 0)),
        profit=float(d.get("profit", 0)),
        time=int(datetime.fromisoformat(d["time"].replace("Z", "+00:00")).timestamp()) if d.get("time") else 0,
        comment=d.get("comment", ""),
        reason=3,
    )
