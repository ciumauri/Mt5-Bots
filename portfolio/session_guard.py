"""Sprint 0 — Force Weekend Liquidation (infra pura, zero impacto em backtest).

Sexta >= 21:00 XM: flatten + hibernacao.
Sab/Dom antes de 22:00 XM: hibernacao (sem re-flatten).
Dom >= 22:00 XM: reset e retoma engines.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Sequence

logger = logging.getLogger("session_guard")

WEEKEND_FLATTEN_WEEKDAY = 4
WEEKEND_FLATTEN_HOUR = 21
WEEKEND_RESUME_WEEKDAY = 6
WEEKEND_RESUME_HOUR = 22

FORCE_WEEKEND_LIQUIDATION = True


@dataclass(frozen=True)
class EngineSlot:
    """Descritor agnostico de engine no portfólio live."""

    name: str
    magic: int
    symbol: str
    slippage: int
    terminal: object


@dataclass
class FlattenResult:
    orders_cancelled: int = 0
    positions_closed: int = 0
    dry_run: bool = False


def cancel_or_close_all(
    slot: EngineSlot,
    *,
    reason: str = "WEEKEND_CYCLE_CLOSE",
    dry_run: bool = False,
    trade_cache: dict | None = None,
) -> FlattenResult:
    """Cancela pendentes e zera posicoes do magic no simbolo."""
    cache = trade_cache if trade_cache is not None else {}
    terminal = slot.terminal

    all_symbols = slot.symbol in ("*", "")
    if all_symbols:
        orders = terminal.orders_get() if hasattr(terminal, "orders_get") else None
        positions = terminal.positions_get() if hasattr(terminal, "positions_get") else None
    else:
        orders = terminal.orders_get(symbol=slot.symbol) if hasattr(terminal, "orders_get") else None
        positions = (
            terminal.positions_get(symbol=slot.symbol) if hasattr(terminal, "positions_get") else None
        )
    if orders is None:
        orders = terminal.orders_get() or []
    if positions is None:
        positions = terminal.positions_get() or []

    bot_orders = [o for o in orders if o.magic == slot.magic]
    bot_positions = [p for p in positions if p.magic == slot.magic]

    if dry_run:
        logger.info(
            "[%s] DRY-RUN flatten Engine=%s magic=%s symbol=%s "
            "orders=%d positions=%d reason=%s",
            reason,
            slot.name,
            slot.magic,
            slot.symbol,
            len(bot_orders),
            len(bot_positions),
            reason,
        )
        print(
            f"[{reason}] DRY-RUN Engine: {slot.name} magic={slot.magic} "
            f"symbol={slot.symbol} orders_would_cancel={len(bot_orders)} "
            f"positions_would_close={len(bot_positions)}"
        )
        return FlattenResult(
            orders_cancelled=len(bot_orders),
            positions_closed=len(bot_positions),
            dry_run=True,
        )

    from strategytester5.trade_classes.Trade import CTrade

    fill_symbol = slot.symbol
    if all_symbols:
        fill_symbol = (
            bot_positions[0].symbol
            if bot_positions
            else (bot_orders[0].symbol if bot_orders else "EURUSD")
        )

    key = (slot.magic, fill_symbol if all_symbols else slot.symbol)
    if key not in cache:
        cache[key] = CTrade(
            magic_number=slot.magic,
            deviation_points=slot.slippage,
            filling_type_symbol=fill_symbol,
            terminal=terminal,
        )
    trade = cache[key]

    cancelled = 0
    for order in bot_orders:
        if trade.order_delete(order.ticket):
            cancelled += 1

    closed = 0
    for pos in bot_positions:
        pos_trade = trade
        if all_symbols and pos.symbol != fill_symbol:
            pos_key = (slot.magic, pos.symbol)
            if pos_key not in cache:
                cache[pos_key] = CTrade(
                    magic_number=slot.magic,
                    deviation_points=slot.slippage,
                    filling_type_symbol=pos.symbol,
                    terminal=terminal,
                )
            pos_trade = cache[pos_key]
        if pos_trade.position_close(pos.ticket):
            closed += 1

    print(
        f"[{reason}] All positions flattened. "
        f"Engine: {slot.name} magic={slot.magic} symbol={slot.symbol} "
        f"orders_cancelled={cancelled} positions_closed={closed}"
    )
    return FlattenResult(orders_cancelled=cancelled, positions_closed=closed)


class WeekendGuard:
    def __init__(self, flatten_hour: int = WEEKEND_FLATTEN_HOUR, resume_hour: int = WEEKEND_RESUME_HOUR):
        self.flatten_hour = flatten_hour
        self.resume_hour = resume_hour
        self.is_weekend_active = False
        self._trade_cache: dict = {}

    def reset(self) -> None:
        self.is_weekend_active = False
        self._trade_cache.clear()

    def monitor(
        self,
        engines: Sequence[EngineSlot],
        current_time: datetime,
        *,
        enabled: bool = True,
        dry_run: bool = False,
    ) -> bool:
        """Retorna True se os engines podem executar tick(); False se hibernar."""
        if not enabled:
            self.is_weekend_active = False
            return True

        weekday = current_time.weekday()
        hour = current_time.hour

        if weekday == WEEKEND_FLATTEN_WEEKDAY and hour >= self.flatten_hour:
            if not self.is_weekend_active:
                logger.warning(
                    "[WEEKEND_GUARD] Iniciando liquidacao de final de semana: %s dry_run=%s",
                    current_time,
                    dry_run,
                )
                self._flatten_all_engines(engines, dry_run=dry_run)
                self.is_weekend_active = True
            return False

        if weekday in (5, 6):
            if weekday == WEEKEND_RESUME_WEEKDAY and hour >= self.resume_hour:
                if self.is_weekend_active:
                    logger.info(
                        "[WEEKEND_GUARD] Mercado reaberto. Resetando guard: %s",
                        current_time,
                    )
                    print(f"[WEEKEND_GUARD] Mercado reaberto. Reset guard: {current_time}")
                    self.is_weekend_active = False
                return True

            self.is_weekend_active = True
            return False

        if self.is_weekend_active:
            self.is_weekend_active = False
        return True

    def _flatten_all_engines(self, engines: Sequence[EngineSlot], *, dry_run: bool) -> None:
        total_orders = 0
        total_positions = 0

        for slot in engines:
            try:
                result = cancel_or_close_all(
                    slot,
                    reason="WEEKEND_CYCLE_CLOSE",
                    dry_run=dry_run,
                    trade_cache=self._trade_cache,
                )
                total_orders += result.orders_cancelled
                total_positions += result.positions_closed
            except Exception as exc:
                logger.error(
                    "[ERROR_WEEKEND_FLATTEN] Falha ao zerar engine %s: %s",
                    slot.name,
                    exc,
                )
                print(f"[ERROR_WEEKEND_FLATTEN] Engine={slot.name} erro={exc}")

        if total_orders == 0 and total_positions == 0:
            print("[WEEKEND_CYCLE_CLOSE] All engines flat — nothing to close.")


_DEFAULT_GUARD = WeekendGuard()


def default_guard() -> WeekendGuard:
    return _DEFAULT_GUARD


def check_weekend_liquidation(
    engines: Sequence[EngineSlot],
    current_time: datetime,
    *,
    enabled: bool = FORCE_WEEKEND_LIQUIDATION,
    dry_run: bool = False,
    guard: WeekendGuard | None = None,
) -> bool:
    """Compat live_portfolio: True = hibernar (pular ticks), False = operar."""
    g = guard or _DEFAULT_GUARD
    should_run = g.monitor(engines, current_time, enabled=enabled, dry_run=dry_run)
    return not should_run


def reset_guard_state_for_tests() -> None:
    _DEFAULT_GUARD.reset()
