"""Adapter de execucao SMC — mitigacao Limit (backtest + live)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from strategytester5.trade_classes.Trade import CTrade

from smc_bot import config
from smc_bot.helpers import (
    calc_volume,
    candle_dict,
    count_bot_orders,
    count_bot_positions,
    ensure_symbol,
    get_rates,
)
from smc_bot.liquidity import DailyLiquidity, daily_levels_from_d1
from smc_bot.sessions import SessionManager
from smc_bot.strategy import BotState, SMCSniperStrategy, StrategyResult, TradeContext


@dataclass
class PendingOrder:
    direction: str
    entry: float
    sl: float
    tp: float
    status: str = "PENDING"


class SMCEngine:
    """Simula mitigacao Limit no backtest e envia ordens reais no live."""

    def __init__(self, terminal, symbols=None, pair=None):
        self.terminal = terminal
        self.pair = pair
        self.magic = pair.magic_number if pair else config.MAGIC_NUMBER
        self.risk_percent = pair.risk_percent if pair else config.RISK_PERCENT
        self.symbols = symbols or ([pair.symbol] if pair else config.SYMBOLS)
        self.strategy = SMCSniperStrategy(self.symbols[0])
        self.trades: dict[str, CTrade] = {}
        self._last_bar: dict[str, int] = {}
        self._pending: dict[str, PendingOrder | None] = {s: None for s in self.symbols}
        self._d1_cache: dict[tuple[str, date], DailyLiquidity | None] = {}
        self._verbose = bool(getattr(config, "ENGINE_VERBOSE", False))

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
            self._on_bar(symbol)

    def _levels(self, symbol: str, session_date: date) -> DailyLiquidity | None:
        key = (symbol, session_date)
        if key in self._d1_cache:
            return self._d1_cache[key]

        df_d1 = get_rates(self.terminal, symbol, config.TIMEFRAME_CTX, 10)
        levels = daily_levels_from_d1(df_d1, session_date) if df_d1 is not None else None
        self._d1_cache[key] = levels
        return levels

    def _needs_work(self, dt: datetime, symbol: str) -> bool:
        in_zone = SessionManager.filtrar_janela_operacional(
            dt,
            aceita_london=self.strategy._aceita_london(),
            aceita_ny=self.strategy._aceita_ny(),
        )
        if in_zone or SessionManager.alcancou_fim_do_dia(dt):
            return True
        if self.strategy.state != BotState.IDLE:
            return True
        if self._pending.get(symbol) is not None:
            return True
        return count_bot_positions(self.terminal, self.magic) > 0

    def _on_bar(self, symbol: str) -> None:
        df = get_rates(self.terminal, symbol, config.TIMEFRAME, 5)
        if df is None or len(df) < 3:
            return

        bar_time = int(df["time"].iloc[-1])
        if self._last_bar.get(symbol) == bar_time:
            return
        self._last_bar[symbol] = bar_time

        row = df.iloc[-1]
        dt = SessionManager.bar_datetime(bar_time)
        if dt.weekday() >= 5:
            return

        if not self._needs_work(dt, symbol):
            return

        df = get_rates(self.terminal, symbol, config.TIMEFRAME, 10)
        if df is None or len(df) < 3:
            return

        high = float(row["high"])
        low = float(row["low"])

        self._try_fill_pending(symbol, high, low)
        self._check_intrabar_exits(symbol, high, low)
        self._sync_position_closed(symbol)

        levels = self._levels(symbol, dt.date())
        if levels is None:
            return

        candles = [candle_dict(df.iloc[i]) for i in range(-3, 0)]
        snapshot = self._order_snapshot(symbol)
        result = self.strategy.processar_tick(
            dt, candles, levels.pdh, levels.pdl, snapshot
        )
        self._execute(symbol, result, dt)

    def _order_snapshot(self, symbol: str) -> dict | None:
        if count_bot_positions(self.terminal, self.magic) > 0:
            return {"status": "FILLED", "symbol": symbol}

        pending = self._pending.get(symbol)
        if pending is not None and pending.status == "PENDING":
            return {"status": "PENDING", "symbol": symbol, "direction": pending.direction}

        orders = self.terminal.orders_get(symbol=symbol) if hasattr(self.terminal, "orders_get") else None
        if orders:
            for order in orders:
                if order.magic == self.magic:
                    return {"status": "PENDING", "symbol": symbol}
        return None

    def _try_fill_pending(self, symbol: str, high: float, low: float) -> None:
        pending = self._pending.get(symbol)
        if pending is None or pending.status != "PENDING":
            return

        filled = False
        if pending.direction == "buy_limit" and low <= pending.entry:
            filled = True
            side = "buy"
        elif pending.direction == "sell_limit" and high >= pending.entry:
            filled = True
            side = "sell"

        if not filled:
            return

        sl_dist = abs(pending.entry - pending.sl)
        volume = calc_volume(self.terminal, symbol, sl_dist, self.risk_percent)
        trade = self._trade(symbol)
        ok = (
            trade.buy(volume, symbol, price=pending.entry, sl=pending.sl, tp=pending.tp, comment="SMC long")
            if side == "buy"
            else trade.sell(volume, symbol, price=pending.entry, sl=pending.sl, tp=pending.tp, comment="SMC short")
        )
        if ok:
            self._pending[symbol] = None
            self._check_intrabar_exits(symbol, high, low)
            if self._verbose:
                print(
                    f"[FILL] magic={self.magic} {side.upper()}_LIMIT {symbol} "
                    f"@{pending.entry:.5f} sl={pending.sl:.5f} tp={pending.tp:.5f}"
                )

    def _check_intrabar_exits(self, symbol: str, high: float, low: float) -> None:
        """TP/SL via high/low do M15 — mitigacao e payoff intra-candle."""
        positions = self.terminal.positions_get(symbol=symbol) if hasattr(self.terminal, "positions_get") else None
        if positions is None:
            positions = self.terminal.positions_get()
        if not positions:
            return

        trade = self._trade(symbol)
        buy_type = self.terminal.POSITION_TYPE_BUY

        for pos in positions:
            if pos.magic != self.magic:
                continue

            sl = float(pos.sl)
            tp = float(pos.tp)
            is_buy = pos.type == buy_type
            should_close = False

            if is_buy:
                if sl > 0 and low <= sl:
                    should_close = True
                elif tp > 0 and high >= tp:
                    should_close = True
            else:
                if sl > 0 and high >= sl:
                    should_close = True
                elif tp > 0 and low <= tp:
                    should_close = True

            if should_close:
                trade.position_close(pos.ticket)

    def _sync_position_closed(self, symbol: str) -> None:
        if count_bot_positions(self.terminal, self.magic) == 0:
            self._pending[symbol] = None

    def _execute(self, symbol: str, result: StrategyResult, dt: datetime) -> None:
        action = result.action

        if action == "CANCEL_OR_CLOSE_ALL":
            self._flatten(symbol, result.comment or "FLATTEN")
            return

        if action in ("DISPARAR_SELL_LIMIT", "DISPARAR_BUY_LIMIT") and result.context:
            if count_bot_positions(self.terminal, self.magic) > 0:
                return
            if self._pending.get(symbol) is not None:
                return
            self._place_pending(symbol, result.context)

    def _place_pending(self, symbol: str, ctx: TradeContext) -> None:
        self._pending[symbol] = PendingOrder(
            direction=ctx.direction,
            entry=ctx.entry,
            sl=ctx.sl,
            tp=ctx.tp,
        )
        if self._verbose:
            print(
                f"[LIMIT] magic={self.magic} {ctx.direction.upper()} {symbol} "
                f"@{ctx.entry:.5f} sl={ctx.sl:.5f} tp={ctx.tp:.5f} sweep={ctx.sweep.value}"
            )

    def _flatten(self, symbol: str, reason: str) -> None:
        self._pending[symbol] = None
        self._cancel_orders(symbol)
        self._close_positions(symbol)
        if self._verbose:
            print(f"[FLATTEN] magic={self.magic} {symbol} reason={reason}")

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

    def sincronizar(self, candle_atual: dict, result: StrategyResult) -> str:
        """API auxiliar para testes unitarios de mitigacao."""
        symbol = self.symbols[0]
        self._try_fill_pending(symbol, float(candle_atual["high"]), float(candle_atual["low"]))
        self._execute(symbol, result, datetime.now())
        if self._pending.get(symbol):
            return "ORDER_PLACED"
        if count_bot_positions(self.terminal, self.magic) > 0:
            return "FILL_EXECUTED"
        return "NO_CHANGE"
