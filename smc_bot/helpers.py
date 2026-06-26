import pandas as pd


def is_simulator(terminal) -> bool:
    """Backtest usa simulated_mt5 com current_time(); MT5 live nao."""
    return hasattr(terminal, "current_time")


def send_pending_limit(
    terminal,
    *,
    magic: int,
    direction: str,
    volume: float,
    entry: float,
    symbol: str,
    sl: float,
    tp: float,
    comment: str,
    slippage: int,
) -> int | None:
    """Envia BUY_LIMIT/SELL_LIMIT real ao MT5. Retorna ticket ou None."""
    if direction == "buy_limit":
        order_type = terminal.ORDER_TYPE_BUY_LIMIT
    elif direction == "sell_limit":
        order_type = terminal.ORDER_TYPE_SELL_LIMIT
    else:
        return None

    request = {
        "action": terminal.TRADE_ACTION_PENDING,
        "symbol": symbol,
        "volume": float(volume),
        "type": order_type,
        "price": float(entry),
        "sl": float(sl),
        "tp": float(tp),
        "deviation": slippage,
        "magic": magic,
        "comment": comment,
        "type_time": terminal.ORDER_TIME_GTC,
        "type_filling": terminal.ORDER_FILLING_RETURN,
    }
    result = terminal.order_send(request)
    if result is None:
        return None
    if result.retcode != terminal.TRADE_RETCODE_DONE:
        print(f"[SMC] order_send retcode={result.retcode} {result.comment}")
        return None
    return int(result.order)


def get_rates(terminal, symbol: str, timeframe: int, count: int) -> pd.DataFrame | None:
    """Velas fechadas — pos=0 no MT5 e a vela em formacao."""
    rates = terminal.copy_rates_from_pos(symbol, timeframe, 1, count)
    if rates is None or len(rates) < 1:
        return None
    return pd.DataFrame(rates)


def count_bot_positions(terminal, magic: int) -> int:
    positions = terminal.positions_get()
    if positions is None:
        return 0
    return sum(1 for p in positions if p.magic == magic)


def count_bot_orders(terminal, magic: int) -> int:
    orders = terminal.orders_get()
    if orders is None:
        return 0
    return sum(1 for o in orders if o.magic == magic)


def ensure_symbol(terminal, symbol: str) -> bool:
    if not terminal.symbol_select(symbol, True):
        print(f"[{symbol}] symbol_select falhou: {terminal.last_error()}")
        return False
    return True


def _risk_base_balance(terminal) -> float:
    from smc_bot import config

    account = terminal.account_info() if hasattr(terminal, "account_info") else None
    if account is not None and account.balance > 0:
        return float(account.balance)
    return config.RISK_BASE_BALANCE


def effective_sl_for_sizing(
    sl_distance: float,
    *,
    atr_d1_atual: float | None = None,
) -> float:
    """Piso de SL para sizing — evita lote gigante quando stop cirúrgico é minúsculo."""
    from smc_bot import config

    if sl_distance <= 0:
        return sl_distance
    if not bool(getattr(config, "USE_VOLATILITY_LOT_CAP", False)):
        return sl_distance
    if atr_d1_atual is None or atr_d1_atual <= 0:
        return sl_distance

    floor_frac = float(getattr(config, "VOLATILITY_LOT_ATR_FLOOR", 0.25))
    floor_dist = atr_d1_atual * floor_frac
    return max(sl_distance, floor_dist)


def calc_volume(
    terminal,
    symbol: str,
    sl_distance: float,
    risk_percent: float | None = None,
    *,
    atr_d1_atual: float | None = None,
    atr_d1_mediano: float | None = None,
) -> float:
    from smc_bot import config

    info = terminal.symbol_info(symbol)
    if info is None:
        return config.MIN_LOT

    vol_min = max(info.volume_min, config.MIN_LOT)
    vol_max = min(info.volume_max, config.MAX_LOT)
    vol_step = info.volume_step
    pct = config.RISK_PERCENT if risk_percent is None else risk_percent
    sizing_sl = effective_sl_for_sizing(sl_distance, atr_d1_atual=atr_d1_atual)

    if not config.USE_DYNAMIC_LOT or pct <= 0 or sizing_sl <= 0:
        volume = config.MIN_LOT
    else:
        risk_money = _risk_base_balance(terminal) * (pct / 100)
        money_per_lot = _money_per_lot_at_sl(terminal, symbol, info, sizing_sl)
        volume = risk_money / money_per_lot if money_per_lot > 0 else vol_min

    if bool(getattr(config, "USE_VOLATILITY_LOT_CAP", False)) and atr_d1_atual is not None:
        atr_mediano = atr_d1_mediano
        if atr_mediano and atr_mediano > 0:
            ratio = atr_d1_atual / atr_mediano
            start = float(getattr(config, "VOLATILITY_LOT_CAP_RATIO_START", 1.0))
            if ratio > start:
                scale = min(1.0, start / ratio)
                vol_max = max(vol_min, vol_max * scale)

    volume = max(vol_min, min(vol_max, volume))
    steps = round(volume / vol_step)
    return round(steps * vol_step, 8)


def _money_per_lot_at_sl(terminal, symbol: str, info, sl_distance: float) -> float:
    tick = terminal.symbol_info_tick(symbol)
    if tick is not None and hasattr(terminal, "order_calc_profit"):
        for order_type, price in (
            (terminal.ORDER_TYPE_BUY, tick.ask),
            (terminal.ORDER_TYPE_SELL, tick.bid),
        ):
            sl = price - sl_distance if order_type == terminal.ORDER_TYPE_BUY else price + sl_distance
            loss = terminal.order_calc_profit(order_type, symbol, 1.0, price, sl)
            if loss is not None and loss < 0:
                return abs(loss)

    tick_value = info.trade_tick_value
    tick_size = info.trade_tick_size or info.point
    if tick_value and tick_value > 0 and tick_size > 0:
        return (sl_distance / tick_size) * tick_value

    return info.trade_contract_size * sl_distance if info.trade_contract_size else 0.0


def candle_dict(row) -> dict:
    return {
        "open": float(row["open"]),
        "high": float(row["high"]),
        "low": float(row["low"]),
        "close": float(row["close"]),
        "time": int(row["time"]),
    }
