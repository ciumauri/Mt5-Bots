from strategytester5.trade_classes.Trade import CTrade

from mt5_connect import server_now
from orb_bot import config
from orb_bot.helpers import (
    calc_volume,
    count_bot_orders,
    count_bot_positions,
    ensure_symbol,
    minutes_of_day,
    pos_exists,
)
from orb_bot.strategy import ORBStrategy, Signal


class ORBEngine:
    def __init__(self, terminal, symbols=None, pair=None):
        self.terminal = terminal
        self.pair = pair
        self.magic = pair.magic_number if pair else config.MAGIC_NUMBER
        self.risk_percent = pair.risk_percent if pair else config.RISK_PERCENT
        self.symbols = symbols or ([pair.symbol] if pair else config.SYMBOLS)
        self.strategy = ORBStrategy(terminal)
        self.trades: dict[str, CTrade] = {}

    def _trade(self, symbol: str) -> CTrade:
        if symbol not in self.trades:
            slippage = self.pair.slippage if self.pair else config.SLIPPAGE
            self.trades[symbol] = CTrade(
                magic_number=self.magic,
                deviation_points=slippage,
                filling_type_symbol=symbol,
                terminal=self.terminal,
            )
        return self.trades[symbol]

    def tick(self) -> None:
        for symbol in self.symbols:
            if not ensure_symbol(self.terminal, symbol):
                continue

            self._sync_fills(symbol)
            self._eod_flatten(symbol)

            if count_bot_positions(self.terminal, self.magic) >= config.MAX_TOTAL_POSITIONS:
                continue

            signal = self.strategy.analyze(symbol)
            if signal is None:
                continue

            if signal.action == "place_stops":
                self._place_stops(symbol)
            elif signal.action == "cancel_stops":
                self._cancel_orders(symbol)
            elif signal.action == "market":
                self._execute_market(signal)

    def _sync_fills(self, symbol: str) -> None:
        state = self.strategy._state(symbol)
        if count_bot_positions(self.terminal, self.magic) > 0:
            state.traded = True
            if count_bot_orders(self.terminal, self.magic) > 0:
                self._cancel_orders(symbol)

    def _eod_flatten(self, symbol: str) -> None:
        now = server_now(self.terminal, self.symbols)
        if now.weekday() >= 5:
            return

        state = self.strategy._state(symbol)
        eod_min = minutes_of_day(config.EOD_HOUR, config.EOD_MINUTE)
        if minutes_of_day(now.hour, now.minute) < eod_min:
            return
        if state.eod_done:
            return

        self._close_positions(symbol)
        self._cancel_orders(symbol)
        state.eod_done = True

    def _close_positions(self, symbol: str) -> None:
        positions = self.terminal.positions_get(symbol=symbol) if hasattr(self.terminal, "positions_get") else None
        if positions is None:
            positions = self.terminal.positions_get()
        if not positions:
            return

        trade = self._trade(symbol)
        for pos in positions:
            if pos.magic != self.magic:
                continue
            trade.position_close(pos.ticket)

    def _cancel_orders(self, symbol: str) -> None:
        orders = self.terminal.orders_get(symbol=symbol) if hasattr(self.terminal, "orders_get") else None
        if orders is None:
            orders = self.terminal.orders_get()
        if not orders:
            return

        trade = self._trade(symbol)
        for order in orders:
            if order.magic != self.magic:
                continue
            trade.order_delete(order.ticket)

    def _place_stops(self, symbol: str) -> None:
        levels = self.strategy.stop_levels(symbol)
        if levels is None:
            return

        buy_p, buy_sl, buy_tp, sell_p, sell_sl, sell_tp = levels
        trade = self._trade(symbol)

        buy_risk = abs(buy_p - buy_sl)
        sell_risk = abs(sell_sl - sell_p)
        buy_vol = calc_volume(self.terminal, symbol, buy_risk, self.risk_percent)
        sell_vol = calc_volume(self.terminal, symbol, sell_risk, self.risk_percent)

        from portfolio.ai_gate import authorize_entry

        placed: list[str] = []
        if not pos_exists(self.terminal, symbol, self.magic, self.terminal.POSITION_TYPE_BUY):
            if authorize_entry(
                self.terminal,
                kind="orb",
                magic=self.magic,
                symbol=symbol,
                side="buy",
                entry=buy_p,
                sl=buy_sl,
                tp=buy_tp,
                timeframe=config.TIMEFRAME,
                timeframe_label="M15",
            ):
                trade.buy_stop(buy_vol, buy_p, symbol, sl=buy_sl, tp=buy_tp, comment="ORB buy stop")
                placed.append(f"buy@{buy_p:.2f}")
        if not pos_exists(self.terminal, symbol, self.magic, self.terminal.POSITION_TYPE_SELL):
            if authorize_entry(
                self.terminal,
                kind="orb",
                magic=self.magic,
                symbol=symbol,
                side="sell",
                entry=sell_p,
                sl=sell_sl,
                tp=sell_tp,
                timeframe=config.TIMEFRAME,
                timeframe_label="M15",
            ):
                trade.sell_stop(sell_vol, sell_p, symbol, sl=sell_sl, tp=sell_tp, comment="ORB sell stop")
                placed.append(f"sell@{sell_p:.2f}")

        if placed:
            print(f"[STOPS] magic={self.magic} {symbol} {' '.join(placed)}")

    def _execute_market(self, signal: Signal) -> None:
        pos_type = (
            self.terminal.POSITION_TYPE_BUY
            if signal.direction == "buy"
            else self.terminal.POSITION_TYPE_SELL
        )
        if pos_exists(self.terminal, signal.symbol, self.magic, pos_type):
            return

        from portfolio.ai_gate import authorize_entry

        if not authorize_entry(
            self.terminal,
            kind="orb",
            magic=self.magic,
            symbol=signal.symbol,
            side=signal.direction,
            entry=signal.entry,
            sl=signal.sl,
            tp=signal.tp,
            timeframe=config.TIMEFRAME,
            timeframe_label="M15",
        ):
            return

        sl_dist = abs(signal.entry - signal.sl)
        volume = calc_volume(self.terminal, signal.symbol, sl_dist, self.risk_percent)
        trade = self._trade(signal.symbol)

        if signal.direction == "buy":
            ok = trade.buy(
                volume=volume,
                symbol=signal.symbol,
                price=signal.entry,
                sl=signal.sl,
                tp=signal.tp,
                comment=signal.comment,
            )
        else:
            ok = trade.sell(
                volume=volume,
                symbol=signal.symbol,
                price=signal.entry,
                sl=signal.sl,
                tp=signal.tp,
                comment=signal.comment,
            )

        if ok:
            print(
                f"[TRADE] magic={self.magic} {signal.direction.upper()} {signal.symbol} "
                f"vol={volume} sl={signal.sl:.2f} tp={signal.tp:.2f}"
            )
        else:
            print(f"[ERRO] magic={self.magic} {signal.symbol}: {self.terminal.last_error()}")
