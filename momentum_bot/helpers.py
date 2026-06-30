"""Helpers live Momentum — volume equal-weight e posições MT5."""

from __future__ import annotations

import time

from momentum_bot import config

_RETCODE_MARKET_CLOSED = 10018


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


def quote_age_seconds(terminal, symbol: str) -> float | None:
    tick = terminal.symbol_info_tick(symbol)
    if tick is None or not tick.time:
        return None
    return max(0.0, time.time() - float(tick.time))


def is_symbol_tradeable(terminal, symbol: str, *, max_quote_age_sec: float = 900.0) -> bool:
    """True se o simbolo aceita deal e o tick parece vivo (mercado aberto)."""
    info = terminal.symbol_info(symbol)
    if info is None:
        return False
    trade_full = getattr(terminal, "SYMBOL_TRADE_MODE_FULL", 4)
    if int(info.trade_mode) != trade_full:
        return False
    tick = terminal.symbol_info_tick(symbol)
    if tick is None or not tick.ask or not tick.bid:
        return False
    age = quote_age_seconds(terminal, symbol)
    if age is None or age > max_quote_age_sec:
        return False
    return True


def resolve_filling(terminal, symbol: str) -> int:
    info = terminal.symbol_info(symbol)
    if info is None:
        return terminal.ORDER_FILLING_RETURN
    mode = int(info.filling_mode)
    if mode & 4:
        return terminal.ORDER_FILLING_RETURN
    if mode & 2:
        return terminal.ORDER_FILLING_IOC
    if mode & 1:
        return terminal.ORDER_FILLING_FOK
    return terminal.ORDER_FILLING_RETURN


def send_market_buy(
    terminal,
    *,
    magic: int,
    symbol: str,
    volume: float,
    price: float,
    comment: str,
    slippage: int,
) -> tuple[bool, str]:
    """Market buy via order_send com filling correto. Retorna (ok, motivo)."""
    request = {
        "action": terminal.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": float(volume),
        "type": terminal.ORDER_TYPE_BUY,
        "price": float(price),
        "deviation": slippage,
        "magic": magic,
        "comment": comment[:31],
        "type_time": terminal.ORDER_TIME_GTC,
        "type_filling": resolve_filling(terminal, symbol),
    }
    result = terminal.order_send(request)
    if result is None:
        err = terminal.last_error()
        return False, f"order_send=None {err}"

    done = terminal.TRADE_RETCODE_DONE
    if result.retcode == done:
        return True, f"deal={getattr(result, 'deal', 0)}"

    if int(result.retcode) == _RETCODE_MARKET_CLOSED:
        return False, "mercado_fechado"

    return False, f"retcode={result.retcode} {getattr(result, 'comment', '')}"


def calc_equal_weight_volume(terminal, symbol: str, target_notional: float) -> float:
    """Volume para ~notional alvo (margin CFD quando disponivel)."""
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

    if hasattr(terminal, "order_calc_margin"):
        best = 0.0
        lo = vol_min
        hi = vol_max
        for _ in range(48):
            if hi < lo:
                break
            mid = round((lo + hi) / 2.0 / vol_step) * vol_step
            mid = max(vol_min, min(vol_max, mid))
            margin = terminal.order_calc_margin(terminal.ORDER_TYPE_BUY, symbol, mid, price)
            if margin is None or margin <= 0:
                break
            if margin <= target_notional:
                best = mid
                lo = mid + vol_step
            else:
                hi = mid - vol_step
        if best >= vol_min:
            return round(best, 8)

    contract = float(info.trade_contract_size or 0.0)
    if contract <= 0:
        contract = 1.0 if price > 10 else 100_000.0

    lot_notional = contract * price
    if lot_notional <= 0:
        return vol_min

    volume = target_notional / lot_notional
    volume = max(vol_min, min(vol_max, volume))
    steps = round(volume / vol_step)
    return round(steps * vol_step, 8)
