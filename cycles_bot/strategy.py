"""Regras da Teoria dos Ciclos — CA, C1, gatilhos e virada de mão."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Literal

from cycles_bot import config
from cycles_bot.helpers import bar_datetime, price_to_points

Direction = Literal["buy", "sell"]


@dataclass
class ChannelState:
    session_date: date | None = None
    ca_high: float = 0.0
    ca_low: float = 0.0
    ca_size_price: float = 0.0
    ca_size_points: float = 0.0
    is_fatiado: bool = False
    ca_ready: bool = False
    c1_formed: bool = False
    gatilho_buy: float | None = None
    gatilho_sell: float | None = None
    ca_bars_seen: int = 0
    virada_usada: bool = False
    trades_today: int = 0


@dataclass
class OpenTrade:
    direction: Direction
    entry: float
    sl: float
    tp: float
    is_virada: bool = False


@dataclass
class ClosedTrade:
    session_date: date
    direction: Direction
    entry: float
    exit: float
    sl: float
    pnl_price: float
    result: Literal["TP", "SL"]
    is_virada: bool


@dataclass
class DayContext:
    state: ChannelState = field(default_factory=ChannelState)
    open_trade: OpenTrade | None = None
    closed: list[ClosedTrade] = field(default_factory=list)


def _block_size_price(ca_size: float, *, is_fatiado: bool, for_virada: bool) -> float:
    base = ca_size if is_fatiado else ca_size * 2.0
    if for_virada:
        levels = config.TARGET_LEVELS_VIRADA
    else:
        levels = getattr(config, "FIRST_TRADE_TP_LEVELS", config.TARGET_LEVELS_NORMAL)
    return base * levels


def _set_fatiado_triggers(state: ChannelState) -> None:
    state.is_fatiado = True
    state.c1_formed = True
    state.gatilho_buy = state.ca_high
    state.gatilho_sell = state.ca_low


def _apply_c1(state: ChannelState, direction: Direction) -> None:
    span = state.ca_size_price
    if direction == "buy":
        state.gatilho_buy = state.ca_high + span
        state.gatilho_sell = state.ca_low
    else:
        state.gatilho_sell = state.ca_low - span
        state.gatilho_buy = state.ca_high
    state.c1_formed = True


def build_ca_from_bars(
    bars: list[dict],
    session_date: date,
    point: float,
    max_ca_points: float,
) -> ChannelState | None:
    """Forma CA a partir de exatamente CA_BARS velas M15 da abertura."""
    if len(bars) < config.CA_BARS:
        return None

    highs = [float(b["high"]) for b in bars]
    lows = [float(b["low"]) for b in bars]
    ca_high = max(highs)
    ca_low = min(lows)
    ca_size = ca_high - ca_low
    ca_pts = ca_size / point if point > 0 else ca_size

    state = ChannelState(
        session_date=session_date,
        ca_high=ca_high,
        ca_low=ca_low,
        ca_size_price=ca_size,
        ca_size_points=ca_pts,
        ca_ready=True,
        ca_bars_seen=len(bars),
    )

    if ca_pts > max_ca_points:
        _set_fatiado_triggers(state)
    return state


def try_form_c1_on_close(state: ChannelState, close: float) -> None:
    if state.is_fatiado or state.c1_formed or not state.ca_ready:
        return
    if close > state.ca_high:
        _apply_c1(state, "buy")
    elif close < state.ca_low:
        _apply_c1(state, "sell")


def _entry_from_trigger(direction: Direction, trigger: float, row: dict) -> float:
    o, h, l = float(row["open"]), float(row["high"]), float(row["low"])
    if direction == "buy":
        return trigger if o <= trigger else max(trigger, l)
    return trigger if o >= trigger else min(trigger, h)


def _sl_tp(
    direction: Direction,
    entry: float,
    state: ChannelState,
    *,
    is_virada: bool,
) -> tuple[float, float]:
    block = _block_size_price(state.ca_size_price, is_fatiado=state.is_fatiado, for_virada=is_virada)
    if direction == "buy":
        sl = state.gatilho_sell if state.gatilho_sell is not None else state.ca_low
        tp = entry + block
    else:
        sl = state.gatilho_buy if state.gatilho_buy is not None else state.ca_high
        tp = entry - block
    return sl, tp


def try_open_trade(
    ctx: DayContext,
    row: dict,
    *,
    count_trade: bool = True,
) -> OpenTrade | None:
    state = ctx.state
    if ctx.open_trade is not None:
        return None
    if state.trades_today >= config.MAX_TRADES_PER_DAY:
        return None
    if not state.ca_ready:
        return None
    if not state.is_fatiado and not state.c1_formed:
        return None

    h, l = float(row["high"]), float(row["low"])

    if state.gatilho_buy is not None and h >= state.gatilho_buy:
        entry = _entry_from_trigger("buy", state.gatilho_buy, row)
        sl, tp = _sl_tp("buy", entry, state, is_virada=False)
        trade = OpenTrade("buy", entry, sl, tp, is_virada=False)
        ctx.open_trade = trade
        if count_trade:
            state.trades_today += 1
        return trade

    if state.gatilho_sell is not None and l <= state.gatilho_sell:
        entry = _entry_from_trigger("sell", state.gatilho_sell, row)
        sl, tp = _sl_tp("sell", entry, state, is_virada=False)
        trade = OpenTrade("sell", entry, sl, tp, is_virada=False)
        ctx.open_trade = trade
        if count_trade:
            state.trades_today += 1
        return trade

    return None


def _bar_hit_sl_first(
    direction: Direction,
    row: dict,
    sl: float,
    tp: float,
    *,
    spread: float = 0.0,
    tp_on_close: bool = False,
) -> str | None:
    """OHLC em bid (padrao MT5). Sell usa ask = bid + spread para TP/SL.

    `tp_on_close=True` so confirma TP no close da barra (pavio nao conta) —
    modelo pessimista tipico para aproximar fill live; SL continua no extreme.
    """
    h, l, c = float(row["high"]), float(row["low"]), float(row["close"])
    if direction == "buy":
        hit_sl = l <= sl
        hit_tp = (c >= tp) if tp_on_close else (h >= tp)
    else:
        hit_sl = h >= sl - spread
        hit_tp = (c <= tp - spread) if tp_on_close else (l <= tp - spread)

    if hit_sl and hit_tp:
        return "SL"
    if hit_sl:
        return "SL"
    if hit_tp:
        return "TP"
    return None


def close_or_manage(
    ctx: DayContext,
    row: dict,
    session_date: date,
    *,
    spread: float = 0.0,
    tp_on_close: bool = False,
) -> ClosedTrade | None:
    trade = ctx.open_trade
    if trade is None:
        return None

    outcome = _bar_hit_sl_first(
        trade.direction,
        row,
        trade.sl,
        trade.tp,
        spread=spread,
        tp_on_close=tp_on_close,
    )
    if outcome is None:
        return None

    exit_px = trade.tp if outcome == "TP" else trade.sl
    pnl = (exit_px - trade.entry) if trade.direction == "buy" else (trade.entry - exit_px)
    closed = ClosedTrade(
        session_date=session_date,
        direction=trade.direction,
        entry=trade.entry,
        exit=exit_px,
        sl=trade.sl,
        pnl_price=pnl,
        result=outcome,
        is_virada=trade.is_virada,
    )
    ctx.closed.append(closed)
    ctx.open_trade = None

    virada_ok = config.ALLOW_VIRADA_MAO
    if virada_ok and getattr(config, "VIRADA_ONLY_IF_NORMAL", False) and ctx.state.is_fatiado:
        virada_ok = False

    if (
        outcome == "SL"
        and virada_ok
        and not ctx.state.virada_usada
        and ctx.state.trades_today < config.MAX_TRADES_PER_DAY
    ):
        _try_virada_mao(ctx, row, session_date, stopped=trade)

    return closed


def _try_virada_mao(
    ctx: DayContext,
    row: dict,
    session_date: date,
    *,
    stopped: OpenTrade,
) -> None:
    state = ctx.state
    h, l = float(row["high"]), float(row["low"])

    if stopped.direction == "sell" and state.gatilho_buy is not None and h >= state.gatilho_buy:
        entry = _entry_from_trigger("buy", state.gatilho_buy, row)
        sl, tp = _sl_tp("buy", entry, state, is_virada=True)
        ctx.open_trade = OpenTrade("buy", entry, sl, tp, is_virada=True)
        state.virada_usada = True
        state.trades_today += 1
    elif stopped.direction == "buy" and state.gatilho_sell is not None and l <= state.gatilho_sell:
        entry = _entry_from_trigger("sell", state.gatilho_sell, row)
        sl, tp = _sl_tp("sell", entry, state, is_virada=True)
        ctx.open_trade = OpenTrade("sell", entry, sl, tp, is_virada=True)
        state.virada_usada = True
        state.trades_today += 1


def is_ca_bar(dt: datetime) -> bool:
    """Primeiras CA_BARS velas M15 a partir de CA_OPEN_HOUR."""
    if dt.hour != config.CA_OPEN_HOUR:
        return False
    start_min = config.CA_OPEN_MINUTE
    bar_min = dt.hour * 60 + dt.minute
    open_min = config.CA_OPEN_HOUR * 60 + start_min
    slot = bar_min - open_min
    if slot < 0:
        return False
    return slot < config.CA_BARS * 15


def is_post_ca(dt: datetime) -> bool:
    bar_min = dt.hour * 60 + dt.minute
    return bar_min >= config.CA_OPEN_HOUR * 60 + config.CA_OPEN_MINUTE + config.CA_BARS * 15


@dataclass
class Signal:
    symbol: str
    direction: str
    entry: float
    sl: float
    tp: float
    comment: str = ""
    is_virada: bool = False


class CyclesStrategy:
    """Estrategia live — uma barra M15 por tick."""

    def __init__(self, terminal):
        self.terminal = terminal
        self._last_bar: dict[str, int] = {}
        self._ctx: dict[str, DayContext] = {}
        self._pending_virada: dict[str, bool] = {}

    def _context(self, symbol: str) -> DayContext:
        if symbol not in self._ctx:
            self._ctx[symbol] = DayContext()
        return self._ctx[symbol]

    def reset_day_if_needed(self, symbol: str, session_date: date) -> None:
        ctx = self._context(symbol)
        if ctx.state.session_date != session_date:
            self._ctx[symbol] = DayContext(state=ChannelState(session_date=session_date))
            self._pending_virada[symbol] = False

    def sync_trades_today(self, symbol: str, magic: int, session_date: date) -> int:
        """Conta entradas reais no broker — fonte de verdade para o limite diario.

        Usa janela ampla em epoch (vespera 20:00 ate amanha 06:00 servidor) para
        nao perder deals por deslocamento UTC vs hora do broker. Se o historico
        falhar, preserva o contador em memoria — nunca zera o limite.
        """
        from datetime import datetime, time, timedelta, timezone

        ctx = self._context(symbol)
        # Janela folgada em torno do dia de sessao (hora civil do servidor).
        start = datetime.combine(
            session_date, time(0, 0), tzinfo=timezone.utc
        ) - timedelta(hours=6)
        end = datetime.combine(
            session_date, time(23, 59, 59), tzinfo=timezone.utc
        ) + timedelta(hours=6)

        deals = self.terminal.history_deals_get(start, end)
        if deals is None:
            return ctx.state.trades_today

        counted = 0
        for d in deals:
            if d.magic != magic or d.symbol != symbol or d.entry != 0:
                continue
            deal_day = datetime.fromtimestamp(d.time, tz=timezone.utc).date()
            # tick.time no XM ja vem em hora do servidor (ver server_now)
            if deal_day == session_date:
                counted += 1

        # Nunca regredir o contador: execute() incrementa na hora do fill
        ctx.state.trades_today = max(ctx.state.trades_today, counted)
        return ctx.state.trades_today

    def register_entry(self, symbol: str) -> int:
        """Incrementa o limite diario no momento do fill (nao espera o sync)."""
        ctx = self._context(symbol)
        ctx.state.trades_today += 1
        return ctx.state.trades_today

    def arm_virada(self, symbol: str) -> None:
        self._pending_virada[symbol] = True

    def analyze(self, symbol: str) -> Signal | None:
        from cycles_bot.helpers import get_rates

        df = get_rates(self.terminal, symbol, config.TIMEFRAME, 32)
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
        ctx = self._context(symbol)
        state = ctx.state

        info = self.terminal.symbol_info(symbol)
        point = float(info.point) if info else 0.01
        max_pts = float(getattr(config, "MAX_CA_NORMAL_POINTS", 600.0))

        if not state.ca_ready:
            self._try_build_ca(ctx, symbol, dt, point, max_pts)

        if not state.ca_ready or not is_post_ca(dt):
            return None

        r = row.to_dict()
        try_form_c1_on_close(state, float(r["close"]))

        if self._pending_virada.get(symbol) and state.trades_today < config.MAX_TRADES_PER_DAY:
            sig = self._try_virada_signal(ctx, symbol, r)
            if sig:
                self._pending_virada[symbol] = False
                return sig

        trade = try_open_trade(ctx, r, count_trade=False)
        if trade is None:
            return None

        from cycles_bot.volatility import log_entry_setup, log_vol_reject, vol_guard_reason

        log_entry_setup(symbol, trade.direction, is_virada=trade.is_virada)
        reason, meta = vol_guard_reason(self.terminal, symbol, r, df)
        if reason is not None:
            ctx.open_trade = None
            log_vol_reject(
                symbol,
                reason,
                vol_ratio=meta.get("vol_ratio"),
                atr_ratio=meta.get("atr_ratio"),
            )
            return None

        ctx.open_trade = None  # live: posicao no broker, nao no ctx

        tick = self.terminal.symbol_info_tick(symbol)
        if tick is None:
            return None
        entry = float(tick.ask) if trade.direction == "buy" else float(tick.bid)
        return Signal(
            symbol=symbol,
            direction=trade.direction,
            entry=entry,
            sl=trade.sl,
            tp=trade.tp,
            comment="Cycles virada" if trade.is_virada else "Cycles CA/C1",
            is_virada=trade.is_virada,
        )

    def _try_build_ca(
        self, ctx: DayContext, symbol: str, dt: datetime, point: float, max_pts: float
    ) -> None:
        from cycles_bot.helpers import get_rates

        hist = get_rates(self.terminal, symbol, config.TIMEFRAME, 48)
        if hist is None:
            return

        ca_bars: list[dict] = []
        for i in range(len(hist)):
            row_i = hist.iloc[i]
            bdt = bar_datetime(int(row_i["time"]))
            if bdt.date() != dt.date():
                continue
            if is_ca_bar(bdt):
                ca_bars.append(row_i.to_dict())

        if len(ca_bars) < config.CA_BARS:
            return

        built = build_ca_from_bars(ca_bars[: config.CA_BARS], dt.date(), point, max_pts)
        if built is None:
            return
        ctx.state = built
        mode = "FATIADO" if built.is_fatiado else "NORMAL"
        print(
            f"[CYCLES] CA {dt.date()} {symbol} {mode} "
            f"hi={built.ca_high:.2f} lo={built.ca_low:.2f} ({built.ca_size_points:.0f} pts)"
        )

    def _try_virada_signal(self, ctx: DayContext, symbol: str, row: dict) -> Signal | None:
        state = ctx.state
        virada_ok = config.ALLOW_VIRADA_MAO
        if virada_ok and getattr(config, "VIRADA_ONLY_IF_NORMAL", False) and state.is_fatiado:
            return None
        if state.virada_usada:
            return None

        h, l = float(row["high"]), float(row["low"])
        direction = None
        trigger = None
        if state.gatilho_buy is not None and h >= state.gatilho_buy:
            direction = "buy"
            trigger = state.gatilho_buy
        elif state.gatilho_sell is not None and l <= state.gatilho_sell:
            direction = "sell"
            trigger = state.gatilho_sell
        if direction is None:
            return None

        from cycles_bot.volatility import log_entry_setup, log_vol_reject, vol_guard_reason
        from cycles_bot.helpers import get_rates as _get_rates

        df = _get_rates(self.terminal, symbol, config.TIMEFRAME, 32)
        if df is not None:
            log_entry_setup(symbol, direction, is_virada=True)
            reason, meta = vol_guard_reason(self.terminal, symbol, row, df)
            if reason is not None:
                log_vol_reject(
                    symbol,
                    reason,
                    vol_ratio=meta.get("vol_ratio"),
                    atr_ratio=meta.get("atr_ratio"),
                )
                return None

        entry = _entry_from_trigger(direction, trigger, row)
        sl, tp = _sl_tp(direction, entry, state, is_virada=True)
        state.virada_usada = True

        tick = self.terminal.symbol_info_tick(symbol)
        if tick is None:
            return None
        live_entry = float(tick.ask) if direction == "buy" else float(tick.bid)
        return Signal(
            symbol=symbol,
            direction=direction,
            entry=live_entry,
            sl=sl,
            tp=tp,
            comment="Cycles virada",
            is_virada=True,
        )
