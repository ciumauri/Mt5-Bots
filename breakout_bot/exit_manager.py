"""Gerenciamento de saída opcional: breakeven e trailing ATR H1."""

from dataclasses import dataclass

import pandas as pd
from ta.volatility import average_true_range

from breakout_bot import config
from breakout_bot.helpers import get_rates


@dataclass
class _PositionState:
    initial_risk: float
    be_applied: bool = False


class ExitManager:
    def __init__(self, terminal, magic_number: int | None = None):
        self.terminal = terminal
        self.magic = magic_number if magic_number is not None else config.MAGIC_NUMBER
        self._state: dict[int, _PositionState] = {}

    def manage(self, trades: dict) -> None:
        if not getattr(config, "USE_EXIT_MANAGER", False):
            return

        positions = self.terminal.positions_get()
        if positions is None:
            return

        active = {p.ticket for p in positions if p.magic == self.magic}
        self._state = {t: s for t, s in self._state.items() if t in active}

        for pos in positions:
            if pos.magic != self.magic:
                continue
            self._ensure_state(pos)
            trade = trades.get(pos.symbol)
            if trade is None:
                continue
            self._update(pos, trade)

    def _ensure_state(self, pos) -> None:
        if pos.ticket in self._state:
            return
        risk = abs(pos.price_open - pos.sl)
        self._state[pos.ticket] = _PositionState(initial_risk=risk)

    def _update(self, pos, trade) -> None:
        tick = self.terminal.symbol_info_tick(pos.symbol)
        if tick is None:
            return

        state = self._state[pos.ticket]
        risk = state.initial_risk
        if risk <= 0:
            return

        is_buy = pos.type == self.terminal.POSITION_TYPE_BUY
        price = tick.bid if is_buy else tick.ask
        favor = (price - pos.price_open) if is_buy else (pos.price_open - price)

        new_sl = pos.sl
        new_tp = pos.tp
        be_ratio = float(getattr(config, "BE_RATIO", 1.0))

        if getattr(config, "ENABLE_BREAKEVEN", True) and not state.be_applied and favor >= risk * be_ratio:
            new_sl = self._breakeven_sl(pos, is_buy)
            state.be_applied = True
            print(
                f"[BE] magic={self.magic} {pos.symbol} ticket={pos.ticket} "
                f"sl={pos.sl:.5f}->{new_sl:.5f}"
            )

        trail_ok = getattr(config, "ENABLE_TRAILING", False) and (
            not getattr(config, "TRAILING_AFTER_BE", True) or state.be_applied
        )
        if trail_ok:
            trail_sl = self._trailing_sl(pos, is_buy, price)
            if trail_sl is not None:
                new_sl = self._better_sl(is_buy, new_sl, trail_sl)

        if self._sl_changed(is_buy, pos.sl, new_sl):
            trade.position_modify(pos.ticket, new_sl, new_tp)

    def _breakeven_sl(self, pos, is_buy: bool) -> float:
        info = self.terminal.symbol_info(pos.symbol)
        point = info.point if info else 0.00001
        buffer = point * 5
        # BE com miolo positivo — trava lucro mínimo, não deixa SL ainda no vermelho
        if is_buy:
            return pos.price_open + buffer
        return pos.price_open - buffer

    def _trailing_sl(self, pos, is_buy: bool, price: float) -> float | None:
        period = int(getattr(config, "ATR_PERIOD", 14))
        df = get_rates(self.terminal, pos.symbol, config.TIMEFRAME, period + 5)
        if df is None or len(df) < period:
            return None

        atr = average_true_range(
            df["high"], df["low"], df["close"], window=period
        ).iloc[-1]
        if pd.isna(atr) or atr <= 0:
            return None

        dist = atr * float(getattr(config, "TRAILING_ATR_MULT", 1.0))
        if is_buy:
            return price - dist
        return price + dist

    @staticmethod
    def _better_sl(is_buy: bool, current: float, candidate: float) -> float:
        if is_buy:
            return max(current, candidate)
        return min(current, candidate)

    @staticmethod
    def _sl_changed(is_buy: bool, old: float, new: float) -> bool:
        if abs(old - new) < 1e-9:
            return False
        if is_buy:
            return new > old
        return new < old
