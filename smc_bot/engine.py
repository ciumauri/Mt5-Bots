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
    is_simulator,
    send_pending_limit,
)
from smc_bot.liquidity import DailyLiquidity, daily_levels_from_d1
from smc_bot.sessions import SessionManager
from smc_bot.strategy import BotState, SMCSniperStrategy, StrategyResult, TradeContext
from smc_bot.volatility import atr_regime_from_d1

_D1_LOOKBACK = 60


@dataclass
class PendingOrder:
    direction: str
    entry: float
    sl: float
    tp: float
    status: str = "PENDING"
    ticket: int | None = None


@dataclass
class TrailState:
    entry_bar_time: int | None = None
    bars_after_entry: int = 0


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
        self._trail: dict[str, TrailState] = {}
        self._d1_cache: dict[tuple[str, date], tuple[DailyLiquidity | None, float | None, float | None]] = {}
        self._verbose = bool(getattr(config, "ENGINE_VERBOSE", False))

    def _is_live(self) -> bool:
        return not is_simulator(self.terminal)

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

    def _d1_context(self, symbol: str, session_date: date) -> tuple[DailyLiquidity | None, float | None, float | None]:
        key = (symbol, session_date)
        if key in self._d1_cache:
            cached = self._d1_cache[key]
            return cached

        df_d1 = get_rates(self.terminal, symbol, config.TIMEFRAME_CTX, _D1_LOOKBACK)
        levels = daily_levels_from_d1(df_d1, session_date) if df_d1 is not None else None
        atr_atual = None
        atr_mediano = None
        needs_atr = (
            bool(getattr(config, "USE_REGIME_ADAPTIVE_TP", False))
            or bool(getattr(config, "USE_REGIME_CONDITIONAL_TRAILING", False))
            or bool(getattr(config, "USE_D1_VOL_ENTRY_BLOCK", False))
            or bool(getattr(config, "USE_VOLATILITY_LOT_CAP", False))
        )
        if needs_atr and df_d1 is not None:
            snap = atr_regime_from_d1(
                df_d1,
                session_date,
                period=int(getattr(config, "ATR_PERIOD", 14)),
                median_lookback=int(getattr(config, "ATR_MEDIAN_LOOKBACK", 14)),
            )
            if snap is not None:
                atr_atual = snap.atr_atual
                atr_mediano = snap.atr_mediano

        result = (levels, atr_atual, atr_mediano)
        self._d1_cache[key] = result
        return result

    def _intraday_range(self, symbol: str, session_date: date) -> float | None:
        df = get_rates(self.terminal, symbol, config.TIMEFRAME, 96)
        if df is None or df.empty:
            return None
        today = df[df["time"].map(lambda t: datetime.fromtimestamp(int(t)).date()) == session_date]
        if today.empty:
            return None
        return float(today["high"].max() - today["low"].min())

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

        if self._is_live():
            self._sync_broker_pending(symbol, bar_time)
        else:
            self._try_fill_pending(symbol, high, low, bar_time)
            self._check_intrabar_exits(symbol, high, low)
        self._sync_position_closed(symbol)
        self._bump_trail_counter(symbol, bar_time)

        levels, atr_atual, atr_mediano = self._d1_context(symbol, dt.date())
        if levels is None:
            return

        day_range = self._intraday_range(symbol, dt.date())

        candles = [candle_dict(df.iloc[i]) for i in range(-3, 0)]
        snapshot = self._order_snapshot(symbol)
        result = self.strategy.processar_tick(
            dt,
            candles,
            levels.pdh,
            levels.pdl,
            snapshot,
            atr_d1_atual=atr_atual,
            atr_historico_mediano=atr_mediano,
            day_range=day_range,
        )
        self._execute(symbol, result, dt)

    def _bot_position(self, symbol: str):
        positions = self.terminal.positions_get(symbol=symbol) if hasattr(self.terminal, "positions_get") else None
        if positions is None:
            positions = self.terminal.positions_get()
        if not positions:
            return None
        for pos in positions:
            if pos.magic == self.magic:
                return pos
        return None

    def _bump_trail_counter(self, symbol: str, bar_time: int) -> None:
        if count_bot_positions(self.terminal, self.magic) == 0:
            self._trail.pop(symbol, None)
            return

        state = self._trail.setdefault(symbol, TrailState())
        if state.entry_bar_time is None:
            state.entry_bar_time = bar_time
            return
        if bar_time > state.entry_bar_time:
            state.bars_after_entry += 1

    def _order_snapshot(self, symbol: str) -> dict | None:
        pos = self._bot_position(symbol)
        if pos is not None:
            trail = self._trail.get(symbol, TrailState())
            return {
                "status": "FILLED",
                "symbol": symbol,
                "sl": float(pos.sl),
                "bars_after_entry": trail.bars_after_entry,
            }

        pending = self._pending.get(symbol)
        if pending is not None and pending.status == "PENDING":
            return {"status": "PENDING", "symbol": symbol, "direction": pending.direction}

        orders = self.terminal.orders_get(symbol=symbol) if hasattr(self.terminal, "orders_get") else None
        if orders:
            for order in orders:
                if order.magic == self.magic:
                    return {"status": "PENDING", "symbol": symbol}
        return None

    def _sync_broker_pending(self, symbol: str, bar_time: int) -> None:
        """Live: broker preenche a limit; sincroniza posicao/ticket sem simular fill."""
        pending = self._pending.get(symbol)
        pos = self._bot_position(symbol)

        if pos is not None:
            if pending is not None:
                self._pending[symbol] = None
            trail = self._trail.setdefault(symbol, TrailState())
            if trail.entry_bar_time is None:
                trail.entry_bar_time = bar_time
            if self._verbose:
                print(
                    f"[FILL] magic={self.magic} {symbol} ticket={pos.ticket} "
                    f"@{float(pos.price_open):.5f}"
                )
            return

        if pending is None or pending.status != "PENDING":
            return

        if pending.ticket is None:
            return

        orders = self.terminal.orders_get(symbol=symbol) or []
        if any(o.ticket == pending.ticket and o.magic == self.magic for o in orders):
            return

        self._pending[symbol] = None
        if self._verbose:
            print(f"[LIMIT] magic={self.magic} {symbol} ticket={pending.ticket} cancelada/expirada")

    def _try_fill_pending(self, symbol: str, high: float, low: float, bar_time: int) -> None:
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
        _, atr_atual, atr_mediano = self._d1_context(
            symbol,
            SessionManager.bar_datetime(bar_time).date(),
        )
        volume = calc_volume(
            self.terminal,
            symbol,
            sl_dist,
            self.risk_percent,
            atr_d1_atual=atr_atual,
            atr_d1_mediano=atr_mediano,
        )
        trade = self._trade(symbol)
        ok = (
            trade.buy(volume, symbol, price=pending.entry, sl=pending.sl, tp=pending.tp, comment="SMC long")
            if side == "buy"
            else trade.sell(volume, symbol, price=pending.entry, sl=pending.sl, tp=pending.tp, comment="SMC short")
        )
        if ok:
            self._pending[symbol] = None
            self._trail[symbol] = TrailState(entry_bar_time=bar_time, bars_after_entry=0)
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
            self._trail.pop(symbol, None)

    def _execute(self, symbol: str, result: StrategyResult, dt: datetime) -> None:
        action = result.action

        if action == "CANCEL_OR_CLOSE_ALL":
            self._flatten(symbol, result.comment or "FLATTEN")
            return

        if action == "UPDATE_SL" and result.new_sl is not None:
            self._modify_sl(symbol, result.new_sl)
            return

        if action in ("DISPARAR_SELL_LIMIT", "DISPARAR_BUY_LIMIT") and result.context:
            if count_bot_positions(self.terminal, self.magic) > 0:
                return
            if self._pending.get(symbol) is not None:
                return
            if self._is_live() and count_bot_orders(self.terminal, self.magic) > 0:
                return
            self._place_pending(symbol, result.context, dt)

    def _modify_sl(self, symbol: str, new_sl: float) -> None:
        pos = self._bot_position(symbol)
        if pos is None:
            return

        trade = self._trade(symbol)
        trade.position_modify(pos.ticket, new_sl, float(pos.tp))
        if self._verbose:
            print(
                f"[TRAIL] magic={self.magic} {symbol} ticket={pos.ticket} "
                f"sl={float(pos.sl):.5f}->{new_sl:.5f}"
            )

    def _place_pending(self, symbol: str, ctx: TradeContext, dt: datetime) -> None:
        from portfolio.ai_gate import authorize_entry

        if not authorize_entry(
            self.terminal,
            kind="smc",
            magic=self.magic,
            symbol=symbol,
            side=ctx.direction,
            entry=ctx.entry,
            sl=ctx.sl,
            tp=ctx.tp,
            timeframe=config.TIMEFRAME,
            timeframe_label="M15",
        ):
            return

        _, atr_atual, atr_mediano = self._d1_context(symbol, dt.date())
        if self._is_live():
            sl_dist = abs(ctx.entry - ctx.sl)
            volume = calc_volume(
                self.terminal,
                symbol,
                sl_dist,
                self.risk_percent,
                atr_d1_atual=atr_atual,
                atr_d1_mediano=atr_mediano,
            )
            slippage = self.pair.slippage if self.pair else config.SLIPPAGE
            ticket = send_pending_limit(
                self.terminal,
                magic=self.magic,
                direction=ctx.direction,
                volume=volume,
                entry=ctx.entry,
                symbol=symbol,
                sl=ctx.sl,
                tp=ctx.tp,
                comment="SMC limit",
                slippage=slippage,
            )
            if ticket is None:
                print(
                    f"[ERRO] magic={self.magic} {ctx.direction.upper()} {symbol} "
                    f"@{ctx.entry:.5f}: {self.terminal.last_error()}"
                )
                return

            self._pending[symbol] = PendingOrder(
                direction=ctx.direction,
                entry=ctx.entry,
                sl=ctx.sl,
                tp=ctx.tp,
                ticket=ticket,
            )
            print(
                f"[LIMIT] magic={self.magic} {ctx.direction.upper()} {symbol} "
                f"vol={volume} @{ctx.entry:.5f} sl={ctx.sl:.5f} tp={ctx.tp:.5f} "
                f"ticket={ticket} sweep={ctx.sweep.value}"
            )
            return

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
        self._try_fill_pending(symbol, float(candle_atual["high"]), float(candle_atual["low"]), 0)
        self._execute(symbol, result, datetime.now())
        if self._pending.get(symbol):
            return "ORDER_PLACED"
        if count_bot_positions(self.terminal, self.magic) > 0:
            return "FILL_EXECUTED"
        return "NO_CHANGE"
