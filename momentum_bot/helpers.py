"""Helpers live Momentum — volume equal-weight e posições MT5."""

from __future__ import annotations

import time

import pandas as pd

from momentum_bot import config

_RETCODE_MARKET_CLOSED = 10018


def ensure_symbol(terminal, symbol: str) -> bool:
    if not terminal.symbol_select(symbol, True):
        print(f"[momentum] symbol_select falhou {symbol}: {terminal.last_error()}")
        return False
    return True


def count_bot_positions(terminal, magic: int) -> int | None:
    positions = terminal.positions_get()
    if positions is None:
        return None
    return sum(1 for p in positions if p.magic == magic)


def bot_positions(terminal, magic: int) -> list | None:
    positions = terminal.positions_get()
    if positions is None:
        return None
    return [p for p in positions if p.magic == magic]


def position_volume(terminal, symbol: str, magic: int) -> float:
    positions = bot_positions(terminal, magic)
    if not positions:
        return 0.0
    total = 0.0
    for p in positions:
        if p.symbol == symbol:
            total += float(p.volume)
    return total


def account_equity(terminal) -> float:
    account = terminal.account_info()
    if account is None or account.equity <= 0:
        return 0.0
    return float(account.equity)


def account_margin_free(terminal) -> float:
    account = terminal.account_info()
    if account is None or account.margin_free <= 0:
        return 0.0
    return float(account.margin_free)


def account_snapshot(terminal) -> dict[str, float]:
    """Equity, margem usada e livre — para sizing e logs."""
    account = terminal.account_info()
    if account is None:
        return {
            "equity": 0.0,
            "balance": 0.0,
            "margin": 0.0,
            "margin_free": 0.0,
            "margin_level": 0.0,
        }
    return {
        "equity": float(account.equity),
        "balance": float(account.balance),
        "margin": float(account.margin),
        "margin_free": float(account.margin_free),
        "margin_level": float(account.margin_level or 0.0),
    }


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
    sl: float | None = None,
    tp: float | None = None,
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
    if sl is not None and sl > 0:
        request["sl"] = normalize_price(terminal, symbol, sl)
    if tp is not None and tp > 0:
        request["tp"] = normalize_price(terminal, symbol, tp)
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


def calc_equal_weight_volume(terminal, symbol: str, margin_budget: float) -> float:
    """Volume maximo cujo margin (order_calc_margin) <= margin_budget."""
    if margin_budget <= 0:
        return 0.0

    info = terminal.symbol_info(symbol)
    if info is None:
        return 0.0

    tick = terminal.symbol_info_tick(symbol)
    if tick is None:
        return 0.0

    price = float(tick.ask or tick.bid or 0.0)
    if price <= 0:
        return 0.0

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
            if margin <= margin_budget:
                best = mid
                lo = mid + vol_step
            else:
                hi = mid - vol_step
        if best >= vol_min:
            return round(best, 8)
        return 0.0

    contract = float(info.trade_contract_size or 0.0)
    if contract <= 0:
        contract = 1.0 if price > 10 else 100_000.0

    lot_notional = contract * price
    if lot_notional <= 0:
        return 0.0

    volume = margin_budget / lot_notional
    volume = max(vol_min, min(vol_max, volume))
    steps = round(volume / vol_step)
    volume = round(steps * vol_step, 8)
    return volume if volume >= vol_min else 0.0


def margin_budget_per_asset(
    terminal,
    weight: float,
    *,
    max_margin_usage_percent: float | None = None,
) -> tuple[dict[str, float], float, float]:
    """Orçamento de margem por ativo = % do equity (não da margem livre residual)."""
    snap = account_snapshot(terminal)
    pct = (
        float(max_margin_usage_percent)
        if max_margin_usage_percent is not None
        else float(getattr(config, "MAX_MARGIN_USAGE_PERCENT", 30.0))
    )
    budget_total = snap["equity"] * (pct / 100.0)
    return snap, budget_total, budget_total * weight


def normalize_price(terminal, symbol: str, price: float) -> float:
    info = terminal.symbol_info(symbol)
    if info is None:
        return float(price)
    return round(float(price), info.digits)


def atr_daily(terminal, symbol: str, period: int | None = None) -> float | None:
    """ATR(period) em velas D1 fechadas."""
    p = int(period or getattr(config, "ATR_PERIOD", 14))
    tf = getattr(terminal, "TIMEFRAME_D1", 16408)
    rates = terminal.copy_rates_from_pos(symbol, tf, 1, p + 5)
    if rates is None or len(rates) < p + 1:
        return None

    df = pd.DataFrame(rates)
    high = df["high"].astype(float)
    low = df["low"].astype(float)
    close = df["close"].astype(float)
    prev = close.shift(1)
    tr = pd.concat(
        [high - low, (high - prev).abs(), (low - prev).abs()],
        axis=1,
    ).max(axis=1)
    val = tr.rolling(p, min_periods=p).mean().iloc[-1]
    return float(val) if pd.notna(val) and val > 0 else None


def calc_buy_stop_loss(
    terminal,
    symbol: str,
    entry_price: float,
    *,
    atr_period: int | None = None,
    atr_mult: float | None = None,
) -> float | None:
    """SL de compra: entry - mult×ATR(D1), respeitando trade_stops_level."""
    if entry_price <= 0:
        return None

    period = int(atr_period or getattr(config, "ATR_PERIOD", 14))
    mult = float(atr_mult or getattr(config, "ATR_SL_MULT", 3.0))
    atr = atr_daily(terminal, symbol, period=period)
    if atr is None:
        return None

    sl = entry_price - atr * mult
    info = terminal.symbol_info(symbol)
    if info is None:
        return normalize_price(terminal, symbol, sl)

    point = float(info.point or 0.01)
    stops_level = int(getattr(info, "trade_stops_level", 0) or 0)
    min_dist = stops_level * point
    if min_dist > 0:
        max_allowed_sl = entry_price - min_dist
        if sl > max_allowed_sl:
            sl = max_allowed_sl

    if sl <= 0:
        return None
    return normalize_price(terminal, symbol, sl)
