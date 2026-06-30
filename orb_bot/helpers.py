import pandas as pd
from datetime import datetime, timezone


def get_rates(terminal, symbol: str, timeframe: int, count: int) -> pd.DataFrame | None:
    """Barras M15/H1 fechadas. pos=0 no MT5 e a vela em formacao — ignoramos."""
    rates = terminal.copy_rates_from_pos(symbol, timeframe, 1, count)
    if rates is None or len(rates) < 2:
        return None
    return pd.DataFrame(rates)


def bar_datetime(bar_time: int) -> datetime:
    """Horario da vela = relogio do servidor XM (via timestamp MT5)."""
    return datetime.fromtimestamp(int(bar_time), tz=timezone.utc).replace(tzinfo=None)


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


def count_bot_orders(terminal, magic: int) -> int:
    orders = terminal.orders_get()
    if orders is None:
        return 0
    return sum(1 for o in orders if o.magic == magic)


def _risk_base_balance(terminal) -> float:
    from orb_bot import config

    account = terminal.account_info() if hasattr(terminal, "account_info") else None
    if account is not None and account.balance > 0:
        return float(account.balance)
    return config.RISK_BASE_BALANCE


def calc_volume(
    terminal, symbol: str, sl_distance: float, risk_percent: float | None = None
) -> float:
    from orb_bot import config

    info = terminal.symbol_info(symbol)
    if info is None:
        return config.MIN_LOT

    vol_min = max(info.volume_min, config.MIN_LOT)
    vol_max = min(info.volume_max, config.MAX_LOT)
    vol_step = info.volume_step
    pct = config.RISK_PERCENT if risk_percent is None else risk_percent

    if not config.USE_DYNAMIC_LOT or pct <= 0 or sl_distance <= 0:
        volume = config.MIN_LOT
    else:
        risk_money = _risk_base_balance(terminal) * (pct / 100)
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


def ensure_symbol(terminal, symbol: str) -> bool:
    if not terminal.symbol_select(symbol, True):
        print(f"[{symbol}] symbol_select falhou: {terminal.last_error()}")
        return False
    return True


def minutes_of_day(hour: int, minute: int) -> int:
    return hour * 60 + minute


def macro_trend(
    terminal,
    symbol: str,
    *,
    as_of: datetime | None = None,
    ema_span: int | None = None,
    bars: int | None = None,
    timeframe: int | None = None,
    force: bool = False,
) -> str:
    """Tendencia macro via EMA no timeframe configurado. BULLISH | BEARISH | NEUTRAL."""
    from orb_bot import config

    if not force and not getattr(config, "USE_MACRO_TREND_FILTER", False):
        return "NEUTRAL"

    span = int(ema_span if ema_span is not None else getattr(config, "MACRO_TREND_EMA_SPAN", 21))
    count = int(bars if bars is not None else getattr(config, "MACRO_TREND_BARS", 50))
    tf = timeframe if timeframe is not None else getattr(config, "MACRO_TREND_TIMEFRAME", None)
    if tf is None:
        return "NEUTRAL"

    need = max(count, span + 5)
    if as_of is not None:
        rates = terminal.copy_rates_from(symbol, tf, as_of, need)
        if rates is None or len(rates) < span:
            return "NEUTRAL"
        df = pd.DataFrame(rates)
    else:
        df = get_rates(terminal, symbol, tf, need)
        if df is None or len(df) < span:
            return "NEUTRAL"

    ema = df["close"].ewm(span=span, adjust=False).mean()
    price = float(df["close"].iloc[-1])
    ema_val = float(ema.iloc[-1])
    if price > ema_val:
        return "BULLISH"
    if price < ema_val:
        return "BEARISH"
    return "NEUTRAL"
