import pandas as pd
from datetime import datetime, timezone


def bar_datetime(bar_time: int) -> datetime:
    return datetime.fromtimestamp(int(bar_time), tz=timezone.utc).replace(tzinfo=None)


def get_rates(terminal, symbol: str, timeframe: int, count: int) -> pd.DataFrame | None:
    rates = terminal.copy_rates_from_pos(symbol, timeframe, 1, count)
    if rates is None or len(rates) < 2:
        return None
    return pd.DataFrame(rates)


def price_to_points(symbol_info, price_distance: float) -> float:
    point = float(symbol_info.point) if symbol_info and symbol_info.point else 0.01
    if point <= 0:
        return price_distance
    return price_distance / point


def points_to_price(symbol_info, points: float) -> float:
    point = float(symbol_info.point) if symbol_info and symbol_info.point else 0.01
    return points * point


def ensure_symbol(terminal, symbol: str) -> bool:
    if not terminal.symbol_select(symbol, True):
        print(f"[{symbol}] symbol_select falhou: {terminal.last_error()}")
        return False
    return True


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


def _risk_base_balance(terminal) -> float:
    from cycles_bot import config

    account = terminal.account_info() if hasattr(terminal, "account_info") else None
    if account is not None and account.balance > 0:
        return float(account.balance)
    return config.RISK_BASE_BALANCE


def calc_volume(
    terminal, symbol: str, sl_distance: float, risk_percent: float | None = None
) -> float:
    from cycles_bot import config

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
        tick_value = info.trade_tick_value
        tick_size = info.trade_tick_size or info.point
        money_per_lot = (sl_distance / tick_size) * tick_value if tick_value and tick_size else 0.0
        volume = risk_money / money_per_lot if money_per_lot > 0 else vol_min

    volume = max(vol_min, min(vol_max, volume))
    steps = round(volume / vol_step)
    return round(steps * vol_step, 8)
