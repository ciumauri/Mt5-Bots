import pandas as pd


def get_rates(terminal, symbol: str, timeframe: int, count: int) -> pd.DataFrame | None:
    """Velas fechadas — pos=0 no MT5 é a vela em formação."""
    rates = terminal.copy_rates_from_pos(symbol, timeframe, 1, count)
    if rates is None or len(rates) < min(count, 2):
        return None
    return pd.DataFrame(rates)


def pos_exists(terminal, symbol: str, magic: int, pos_type: int) -> bool:
    positions = terminal.positions_get()
    if positions is None:
        return False
    return any(
        p.symbol == symbol and p.magic == magic and p.type == pos_type
        for p in positions
    )


def count_bot_positions(terminal, magic: int) -> int:
    positions = terminal.positions_get()
    if positions is None:
        return 0
    return sum(1 for p in positions if p.magic == magic)


def ensure_symbol(terminal, symbol: str) -> bool:
    if not terminal.symbol_select(symbol, True):
        print(f"[{symbol}] symbol_select falhou: {terminal.last_error()}")
        return False
    return True


def normalize_price(terminal, symbol: str, price: float) -> float:
    info = terminal.symbol_info(symbol)
    if info is None:
        return price
    return round(float(price), info.digits)


def resolve_filling_type(terminal, symbol: str) -> int:
    info = terminal.symbol_info(symbol)
    if info is None:
        return terminal.ORDER_FILLING_RETURN

    mode = int(info.filling_mode)
    if mode & 2:
        return terminal.ORDER_FILLING_IOC
    if mode & 1:
        return terminal.ORDER_FILLING_FOK
    if mode & 4:
        return terminal.ORDER_FILLING_RETURN
    return terminal.ORDER_FILLING_RETURN


def wick_tolerance(terminal, symbol: str) -> float:
    from ha_trend_bot import config

    info = terminal.symbol_info(symbol)
    if info is None:
        return 1e-4
    return float(info.point) * max(int(config.WICK_TOLERANCE_POINTS), 1)


def macro_trend(terminal, symbol: str) -> str:
    """Tendência macro via EMA no preço real. BULLISH | BEARISH | NEUTRAL."""
    from ha_trend_bot import config

    if not getattr(config, "USE_MACRO_TREND_FILTER", False):
        return "NEUTRAL"

    span = int(getattr(config, "MACRO_TREND_EMA_SPAN", 200))
    count = int(getattr(config, "MACRO_TREND_BARS", span + 20))
    tf = getattr(config, "MACRO_TREND_TIMEFRAME", None) or config.TIMEFRAME

    need = max(count, span + 5)
    df = get_rates(terminal, symbol, tf, need)
    if df is None or len(df) < span:
        return "NEUTRAL"

    ema = df["close"].astype(float).ewm(span=span, adjust=False).mean()
    price = float(df["close"].iloc[-1])
    ema_val = float(ema.iloc[-1])
    if price > ema_val:
        return "BULLISH"
    if price < ema_val:
        return "BEARISH"
    return "NEUTRAL"


def calc_volume_from_percent_sl(
    terminal, symbol: str, entry: float, risk_percent: float | None = None
) -> float:
    from ha_trend_bot import config

    sl_dist = entry * (config.PERCENT_SL / 100.0)
    return calc_volume(terminal, symbol, sl_dist, risk_percent)


def calc_volume(
    terminal, symbol: str, sl_distance: float, risk_percent: float | None = None
) -> float:
    from ha_trend_bot import config

    info = terminal.symbol_info(symbol)
    if info is None:
        return config.MIN_LOT

    vol_min = max(info.volume_min, config.MIN_LOT)
    vol_max = min(info.volume_max, config.MAX_LOT)
    vol_step = info.volume_step
    pct = config.RISK_PERCENT if risk_percent is None else risk_percent

    if not config.USE_DYNAMIC_LOT or pct <= 0 or sl_distance <= 0:
        volume = float(getattr(config, "FIXED_LOT", config.MIN_LOT))
    else:
        account = terminal.account_info() if hasattr(terminal, "account_info") else None
        base = (
            float(account.balance)
            if account is not None and account.balance > 0
            else config.RISK_BASE_BALANCE
        )
        risk_money = base * (pct / 100)
        money_per_lot = _money_per_lot_at_sl(terminal, symbol, info, sl_distance)
        volume = risk_money / money_per_lot if money_per_lot > 0 else vol_min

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


def send_market_deal(
    terminal,
    *,
    magic: int,
    direction: str,
    volume: float,
    symbol: str,
    price: float,
    sl: float,
    tp: float,
    comment: str,
    slippage: int,
) -> tuple[bool, str]:
    order_type = (
        terminal.ORDER_TYPE_BUY if direction == "buy" else terminal.ORDER_TYPE_SELL
    )
    request = {
        "action": terminal.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": float(volume),
        "type": order_type,
        "price": normalize_price(terminal, symbol, price),
        "deviation": slippage,
        "magic": magic,
        "comment": comment[:31],
        "type_time": terminal.ORDER_TIME_GTC,
        "type_filling": resolve_filling_type(terminal, symbol),
    }
    if sl > 0:
        request["sl"] = normalize_price(terminal, symbol, sl)
    if tp > 0:
        request["tp"] = normalize_price(terminal, symbol, tp)

    result = terminal.order_send(request)
    if result is None:
        return False, f"order_send=None {terminal.last_error()}"
    if result.retcode != terminal.TRADE_RETCODE_DONE:
        return False, f"retcode={result.retcode} {result.comment}"
    return True, ""
