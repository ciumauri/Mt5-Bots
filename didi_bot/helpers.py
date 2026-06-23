import pandas as pd
from strategytester5.MQL5.functions import PeriodSeconds


def get_rates(terminal, symbol: str, timeframe: int, count: int) -> pd.DataFrame | None:
    """Velas fechadas — pos=0 no MT5 e a vela em formacao."""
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


def _risk_base_balance(terminal) -> float:
    from didi_bot import config

    account = terminal.account_info() if hasattr(terminal, "account_info") else None
    if account is not None and account.balance > 0:
        return float(account.balance)
    return config.RISK_BASE_BALANCE


def calc_volume(
    terminal, symbol: str, sl_distance: float, risk_percent: float | None = None
) -> float:
    from didi_bot import config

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


def risk_money_for_trade(
    terminal, symbol: str, sl_distance: float, risk_percent: float | None = None
) -> float:
    """Valor em USD arriscado no SL (util para log live)."""
    from didi_bot import config

    pct = config.RISK_PERCENT if risk_percent is None else risk_percent

    if not config.USE_DYNAMIC_LOT or pct <= 0:
        info = terminal.symbol_info(symbol)
        if info is None:
            return 0.0
        money_per_lot = _money_per_lot_at_sl(terminal, symbol, info, sl_distance)
        return money_per_lot * config.MIN_LOT
    return _risk_base_balance(terminal) * (pct / 100)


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


def pip_size(terminal, symbol: str) -> float:
    info = terminal.symbol_info(symbol)
    if info is None:
        return 0.0001
    if info.digits in (3, 5):
        return info.point * 10
    return info.point


def ensure_symbol(terminal, symbol: str) -> bool:
    if not terminal.symbol_select(symbol, True):
        print(f"[{symbol}] symbol_select falhou: {terminal.last_error()}")
        return False
    return True


def is_new_bar(tf: int, current_time_seconds: int) -> bool:
    return current_time_seconds % PeriodSeconds(tf) == 0
