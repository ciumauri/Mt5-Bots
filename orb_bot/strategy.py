from dataclasses import dataclass, field
from datetime import date, datetime

from orb_bot import config
from orb_bot.helpers import bar_datetime, get_rates, macro_trend, minutes_of_day


@dataclass
class Signal:
    symbol: str
    action: str
    direction: str = ""
    entry: float = 0.0
    sl: float = 0.0
    tp: float = 0.0
    box_high: float = 0.0
    box_low: float = 0.0
    comment: str = ""


@dataclass
class DayState:
    session_date: date | None = None
    box_high: float = 0.0
    box_low: float = 0.0
    box_mid: float = 0.0
    box_ready: bool = False
    entry_start_min: int = 0
    traded: bool = False
    stops_placed: bool = False
    stops_cancelled: bool = False
    eod_done: bool = False
    box_bars: list = field(default_factory=list)
    pending_direction: str = ""
    pending_closes: int = 0


class ORBStrategy:
    def __init__(self, terminal):
        self.terminal = terminal
        self._last_bar: dict[str, int] = {}
        self._days: dict[str, DayState] = {}

    def _state(self, symbol: str) -> DayState:
        if symbol not in self._days:
            self._days[symbol] = DayState()
        return self._days[symbol]

    def reset_day_if_needed(self, symbol: str, session_date: date) -> None:
        state = self._state(symbol)
        if state.session_date != session_date:
            self._days[symbol] = DayState(session_date=session_date)

    def analyze(self, symbol: str) -> Signal | None:
        df = get_rates(self.terminal, symbol, config.TIMEFRAME, max(config.VOLUME_LOOKBACK + 5, 20))
        if df is None:
            return None

        bar_time = int(df["time"].iloc[-1])
        if self._last_bar.get(symbol) == bar_time:
            return None
        self._last_bar[symbol] = bar_time

        row = df.iloc[-1]
        dt = bar_datetime(int(row["time"]))
        if dt.weekday() >= 5:
            return None

        self.reset_day_if_needed(symbol, dt.date())
        state = self._state(symbol)

        if not state.box_ready:
            self._try_recover_box(state, symbol, dt, df)
        if not state.box_ready:
            self._build_box(state, dt, row, df, symbol)
            return None

        bar_min = minutes_of_day(dt.hour, dt.minute)
        deadline = minutes_of_day(config.ENTRY_DEADLINE_HOUR, config.ENTRY_DEADLINE_MINUTE)

        if bar_min > deadline:
            if config.ENTRY_TYPE == "STOP_ORDER" and state.stops_placed and not state.stops_cancelled:
                state.stops_cancelled = True
                return Signal(symbol=symbol, action="cancel_stops", comment="entry deadline")
            return None

        if bar_min < state.entry_start_min or state.traded:
            return None

        if config.ENTRY_TYPE == "STOP_ORDER":
            if not state.stops_placed:
                state.stops_placed = True
                return Signal(
                    symbol=symbol,
                    action="place_stops",
                    box_high=state.box_high,
                    box_low=state.box_low,
                    comment="ORB stops",
                )
            return None

        return self._market_signal(symbol, state, row, df)

    def _try_recover_box(self, state: DayState, symbol: str, dt: datetime, df) -> None:
        """Reconstrói caixote do histórico se o live subiu depois das 16:45."""
        bar_min = minutes_of_day(dt.hour, dt.minute)
        box_start = minutes_of_day(config.BOX_OPEN_HOUR, config.BOX_OPEN_MINUTE)
        if bar_min < box_start + config.RANGE_MINUTES:
            return

        hist = get_rates(self.terminal, symbol, config.TIMEFRAME, 96)
        if hist is None:
            return

        box_row = None
        for i in range(len(hist)):
            row_i = hist.iloc[i]
            bdt = bar_datetime(int(row_i["time"]))
            if bdt.date() != dt.date():
                continue
            bm = minutes_of_day(bdt.hour, bdt.minute)
            if config.RANGE_MINUTES == 15 and bm == box_start:
                box_row = row_i
                break
            if config.RANGE_MINUTES == 30 and bm in (box_start, box_start + 15):
                state.box_bars.append(row_i)
                if bm == box_start + 15:
                    state.box_high = max(float(r["high"]) for r in state.box_bars)
                    state.box_low = min(float(r["low"]) for r in state.box_bars)
                    state.box_mid = (state.box_high + state.box_low) / 2.0
                    state.box_ready = True
                    state.entry_start_min = box_start + 30
                    box_row = row_i
                    break

        if config.RANGE_MINUTES == 15 and box_row is not None:
            state.box_high = float(box_row["high"])
            state.box_low = float(box_row["low"])
            state.box_mid = (state.box_high + state.box_low) / 2.0
            state.box_ready = True
            state.entry_start_min = box_start + 15

        if not state.box_ready:
            return

        if self._box_skip_if_too_narrow(state, symbol):
            return

        if config.USE_VOLUME_FILTER and box_row is not None:
            idx = hist.index.get_loc(box_row.name)
            slice_df = hist.iloc[: idx + 1]
            if not self._volume_ok_at(slice_df, box_row):
                state.traded = True
                print(f"[ORB] Caixote {state.session_date} {symbol} recuperado — volume baixo, dia pulado")
                return

        print(
            f"[ORB] Caixote {state.session_date} {symbol} recuperado do historico "
            f"hi={state.box_high:.2f} lo={state.box_low:.2f}"
        )

        deadline = minutes_of_day(config.ENTRY_DEADLINE_HOUR, config.ENTRY_DEADLINE_MINUTE)
        for i in range(len(hist)):
            row_i = hist.iloc[i]
            bdt = bar_datetime(int(row_i["time"]))
            if bdt.date() != dt.date():
                continue
            bm = minutes_of_day(bdt.hour, bdt.minute)
            if bm < state.entry_start_min or bm > deadline:
                continue
            if int(row_i["time"]) >= int(df["time"].iloc[-1]):
                break
            close = float(row_i["close"])
            if close > state.box_high or close < state.box_low:
                idx = hist.index.get_loc(row_i.name)
                if not self._volume_ok_at(hist.iloc[: idx + 1], row_i):
                    continue
                state.traded = True
                print(f"[ORB] Rompimento {bdt:%H:%M} perdido (live offline) — dia encerrado")
                return

    def _build_box(self, state: DayState, dt: datetime, row, df, symbol: str) -> None:
        bar_min = minutes_of_day(dt.hour, dt.minute)
        box_start = minutes_of_day(config.BOX_OPEN_HOUR, config.BOX_OPEN_MINUTE)

        if config.RANGE_MINUTES == 15:
            if bar_min != box_start:
                return
            state.box_high = float(row["high"])
            state.box_low = float(row["low"])
            state.box_mid = (state.box_high + state.box_low) / 2.0
            state.box_ready = True
            state.entry_start_min = box_start + 15
            if self._box_skip_if_too_narrow(state, symbol):
                return
            if config.USE_VOLUME_FILTER and not self._volume_ok_at(df, row):
                state.traded = True
            else:
                print(
                    f"[ORB] Caixote {state.session_date} {symbol} "
                    f"hi={state.box_high:.2f} lo={state.box_low:.2f} "
                    f"entrada a partir de {state.entry_start_min // 60:02d}:{state.entry_start_min % 60:02d}"
                )
            return

        if config.RANGE_MINUTES == 30:
            if bar_min not in (box_start, box_start + 15):
                return
            state.box_bars.append(row)
            if bar_min != box_start + 15:
                return
            state.box_high = max(float(r["high"]) for r in state.box_bars)
            state.box_low = min(float(r["low"]) for r in state.box_bars)
            state.box_mid = (state.box_high + state.box_low) / 2.0
            state.box_ready = True
            state.entry_start_min = box_start + 30
            if self._box_skip_if_too_narrow(state, symbol):
                return
            if config.USE_VOLUME_FILTER and not self._volume_ok_at(df, row):
                state.traded = True

    def _box_skip_if_too_narrow(self, state: DayState, symbol: str) -> bool:
        min_box = float(getattr(config, "MIN_BOX_POINTS", 0) or 0)
        max_box = float(getattr(config, "MAX_BOX_POINTS", 0) or 0)
        size = state.box_high - state.box_low
        if min_box > 0 and size < min_box:
            state.traded = True
            print(
                f"[ORB] Caixote {state.session_date} {symbol} estreito "
                f"({size:.1f}pts < min {min_box:.0f}) — dia pulado"
            )
            return True
        if max_box > 0 and size > max_box:
            state.traded = True
            print(
                f"[ORB] Caixote {state.session_date} {symbol} explosivo "
                f"({size:.1f}pts > max {max_box:.0f}) — dia pulado"
            )
            return True
        return False

    def _volume_ok_at(self, df, row) -> bool:
        if not config.USE_VOLUME_FILTER:
            return True
        lookback = config.VOLUME_LOOKBACK
        if len(df) < lookback + 1:
            return True
        vol_now = float(row["tick_volume"])
        vol_mean = float(df["tick_volume"].iloc[-(lookback + 1) : -1].mean())
        return vol_now > vol_mean

    def _sl_tp(self, direction: str, entry: float, state: DayState) -> tuple[float, float]:
        mode = str(getattr(config, "SL_MODE", "mid")).lower()
        box_size = state.box_high - state.box_low
        use_extreme = mode == "extreme" or box_size < config.NARROW_BOX_POINTS
        if use_extreme:
            sl = state.box_low if direction == "buy" else state.box_high
        else:
            sl = state.box_mid

        risk = abs(entry - sl)
        if risk <= 0:
            return sl, entry

        if direction == "buy":
            tp = entry + risk * config.PAYOFF_RR
        else:
            tp = entry - risk * config.PAYOFF_RR
        return sl, tp

    def _macro_allows(self, symbol: str, direction: str, bar_time: int) -> bool:
        if not getattr(config, "USE_MACRO_TREND_FILTER", False):
            return True
        trend = macro_trend(self.terminal, symbol, as_of=bar_datetime(bar_time))
        span = getattr(config, "MACRO_TREND_EMA_SPAN", 21)
        if direction == "sell" and trend == "BULLISH":
            print(
                f"[ORB FILTRO] SELL bloqueado — H1 BULLISH (EMA{span}) "
                f"contra rompimento de baixa"
            )
            return False
        if direction == "buy" and trend == "BEARISH":
            print(
                f"[ORB FILTRO] BUY bloqueado — H1 BEARISH (EMA{span}) "
                f"contra rompimento de alta"
            )
            return False
        return True

    def _confirmed(self, state: DayState, direction: str) -> bool:
        """Exige N fechamentos seguidos fora do caixote antes de entrar.

        Com CONFIRM_BARS=1 o comportamento e o rompimento imediato de sempre.
        Rompimento que nao se sustenta zera a contagem e o dia segue valido.
        """
        needed = int(getattr(config, "CONFIRM_BARS", 1) or 1)
        if state.pending_direction != direction:
            state.pending_direction = direction
            state.pending_closes = 0
        state.pending_closes += 1
        return state.pending_closes >= needed

    def _market_signal(self, symbol: str, state: DayState, row, df) -> Signal | None:
        if not self._volume_ok_at(df, row):
            return None

        close = float(row["close"])
        buf = float(getattr(config, "BREAKOUT_BUFFER_POINTS", 0) or 0)
        bar_time = int(row["time"])
        tick = self.terminal.symbol_info_tick(symbol)
        if tick is None:
            return None

        if state.box_low - buf <= close <= state.box_high + buf:
            state.pending_direction = ""
            state.pending_closes = 0
            return None

        if close > state.box_high + buf:
            if not self._macro_allows(symbol, "buy", bar_time):
                return None
            if not self._confirmed(state, "buy"):
                return None
            entry = float(tick.ask)
            sl, tp = self._sl_tp("buy", entry, state)
            state.traded = True
            return Signal(
                symbol=symbol,
                action="market",
                direction="buy",
                entry=entry,
                sl=sl,
                tp=tp,
                box_high=state.box_high,
                box_low=state.box_low,
                comment="ORB long",
            )

        if close < state.box_low - buf:
            if not self._macro_allows(symbol, "sell", bar_time):
                return None
            if not self._confirmed(state, "sell"):
                return None
            entry = float(tick.bid)
            sl, tp = self._sl_tp("sell", entry, state)
            state.traded = True
            return Signal(
                symbol=symbol,
                action="market",
                direction="sell",
                entry=entry,
                sl=sl,
                tp=tp,
                box_high=state.box_high,
                box_low=state.box_low,
                comment="ORB short",
            )

        return None

    def stop_levels(self, symbol: str) -> tuple[float, float, float, float, float, float] | None:
        state = self._state(symbol)
        if not state.box_ready:
            return None
        buy_entry = state.box_high
        sell_entry = state.box_low
        buy_sl, buy_tp = self._sl_tp("buy", buy_entry, state)
        sell_sl, sell_tp = self._sl_tp("sell", sell_entry, state)
        return buy_entry, buy_sl, buy_tp, sell_entry, sell_sl, sell_tp
