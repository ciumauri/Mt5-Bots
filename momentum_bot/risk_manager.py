"""Proteção assimétrica — stop de emergência por posição (magic 90017)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable

from momentum_bot.helpers import bot_positions


def position_change_percent(terminal, pos) -> float | None:
    """Variação % do preço vs abertura (buy: bid vs open)."""
    open_px = float(pos.price_open)
    if open_px <= 0:
        return None

    tick = terminal.symbol_info_tick(pos.symbol)
    if tick is not None:
        if pos.type == terminal.POSITION_TYPE_BUY:
            current = float(tick.bid or pos.price_current or 0.0)
            return ((current - open_px) / open_px) * 100.0
        current = float(tick.ask or pos.price_current or 0.0)
        return ((open_px - current) / open_px) * 100.0

    current = float(pos.price_current or 0.0)
    if current <= 0:
        return None
    if pos.type == terminal.POSITION_TYPE_BUY:
        return ((current - open_px) / open_px) * 100.0
    return ((open_px - current) / open_px) * 100.0


def monitor_emergency_stops(
    terminal,
    *,
    magic: int,
    max_drawdown_pct: float,
    enabled: bool,
    close_fn: Callable,
    comment_prefix: str = "MOMENTUM",
) -> list[dict]:
    """Fecha posições com queda >= max_drawdown_pct antes do rebalance trimestral."""
    if not enabled or max_drawdown_pct <= 0:
        return []

    closed: list[dict] = []
    positions = bot_positions(terminal, magic)
    if not positions:
        return closed

    for pos in positions:
        pct = position_change_percent(terminal, pos)
        if pct is None or pct > -max_drawdown_pct:
            continue

        if not close_fn(pos):
            print(
                f"[momentum][RISK] ERRO ao fechar {pos.symbol} "
                f"(queda={pct:.2f}% limite=-{max_drawdown_pct:.1f}%)"
            )
            continue

        event = {
            "symbol": pos.symbol,
            "ticket": int(pos.ticket),
            "change_pct": round(pct, 2),
            "limit_pct": max_drawdown_pct,
            "closed_at": datetime.now(timezone.utc).isoformat(),
            "comment": f"{comment_prefix}|EMERGENCY_STOP",
        }
        closed.append(event)
        print(
            f"[momentum][RISK] Stop emergência {pos.symbol} ticket={pos.ticket} "
            f"queda={pct:.2f}% (limite=-{max_drawdown_pct:.1f}%)"
        )

    return closed
