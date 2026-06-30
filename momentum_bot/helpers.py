"""Helpers live Momentum — volume equal-weight e posições MT5."""

from __future__ import annotations

from momentum_bot import config


def ensure_symbol(terminal, symbol: str) -> bool:
    if not terminal.symbol_select(symbol, True):
        print(f"[momentum] symbol_select falhou {symbol}: {terminal.last_error()}")
        return False
    return True


def count_bot_positions(terminal, magic: int) -> int:
    positions = terminal.positions_get()
    if positions is None:
        return 0
    return sum(1 for p in positions if p.magic == magic)


def bot_positions(terminal, magic: int) -> list:
    positions = terminal.positions_get()
    if not positions:
        return []
    return [p for p in positions if p.magic == magic]


def position_volume(terminal, symbol: str, magic: int) -> float:
    total = 0.0
    for p in bot_positions(terminal, magic):
        if p.symbol == symbol:
            total += float(p.volume)
    return total


def account_equity(terminal) -> float:
    account = terminal.account_info()
    if account is None or account.equity <= 0:
        return 0.0
    return float(account.equity)


def market_ask(terminal, symbol: str) -> float | None:
    tick = terminal.symbol_info_tick(symbol)
    if tick is None or not tick.ask:
        return None
    return float(tick.ask)


def calc_equal_weight_volume(terminal, symbol: str, target_notional: float) -> float:
    """Volume aproximado para notional alvo (equal-weight no rebalance)."""
    info = terminal.symbol_info(symbol)
    if info is None:
        return getattr(config, "MIN_LOT", 0.01)

    tick = terminal.symbol_info_tick(symbol)
    if tick is None:
        return max(info.volume_min, getattr(config, "MIN_LOT", 0.01))

    price = float(tick.ask or tick.bid or 0.0)
    if price <= 0:
        return max(info.volume_min, getattr(config, "MIN_LOT", 0.01))

    vol_min = max(info.volume_min, getattr(config, "MIN_LOT", 0.01))
    vol_max = min(info.volume_max, getattr(config, "MAX_LOT", 100.0))
    vol_step = info.volume_step or 0.01

    contract = float(info.trade_contract_size or 0.0)
    if contract <= 0:
        contract = 100_000.0

    lot_notional = contract * price
    if lot_notional <= 0:
        return vol_min

    volume = target_notional / lot_notional
    volume = max(vol_min, min(vol_max, volume))
    steps = round(volume / vol_step)
    return round(steps * vol_step, 8)
