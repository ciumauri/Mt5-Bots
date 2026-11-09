"""Simulador bar-a-bar da Teoria dos Ciclos para backtest offline."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd

from cycles_bot import config
from cycles_bot.helpers import bar_datetime
from cycles_bot.strategy import (
    ChannelState,
    DayContext,
    build_ca_from_bars,
    close_or_manage,
    is_ca_bar,
    is_post_ca,
    try_form_c1_on_close,
    try_open_trade,
)


@dataclass
class SimTrade:
    date: pd.Timestamp
    direction: str
    entry: float
    exit: float
    pnl_usd: float
    pnl_percent: float
    result: str
    is_virada: bool
    ca_points: float
    fatiado: bool


@dataclass
class _BeTracker:
    """Excursao favoravel acumulada em barras ja fechadas, para mover o SL."""

    trade: object | None = None
    risk: float = 0.0
    mfe: float = 0.0
    applied: bool = False

    def follow(self, trade) -> None:
        if trade is None:
            self.trade = None
            return
        if trade is not self.trade:
            self.trade = trade
            self.risk = abs(trade.entry - trade.sl)
            self.mfe = 0.0
            self.applied = False

    def observe(self, trade, row: dict) -> None:
        if trade is None or trade is not self.trade:
            return
        if trade.direction == "buy":
            favor = float(row["high"]) - trade.entry
        else:
            favor = trade.entry - float(row["low"])
        self.mfe = max(self.mfe, favor)

    def initial_risk_of(self, trade) -> float | None:
        """Risco de abertura do trade, valido mesmo apos o SL ir para o entry."""
        if trade is None or trade is not self.trade:
            return None
        return self.risk if self.risk > 0 else None

    def maybe_move_sl(self, trade, be_ratio: float | None, point: float) -> None:
        if be_ratio is None or self.applied or trade is None or trade is not self.trade:
            return
        if self.risk <= 0 or self.mfe < self.risk * be_ratio:
            return
        buffer = point * 5
        trade.sl = trade.entry + buffer if trade.direction == "buy" else trade.entry - buffer
        self.applied = True


def simulate_dataframe(
    df: pd.DataFrame,
    *,
    point: float = 0.01,
    deposit: float = 10_000.0,
    max_ca_points: float | None = None,
    be_ratio: float | None = None,
    spread: float = 0.0,
    risk_percent: float | None = None,
    tp_on_close: bool = True,
    min_sl_points: float | None = None,
) -> tuple[list[SimTrade], float]:
    """Simula todos os dias do DataFrame M15 (colunas OHLC + time).

    `be_ratio` move o SL para o entry quando a excursao favoravel atinge esse
    multiplo do risco inicial. O gatilho so considera barras ja fechadas — sem
    isso o resultado assumiria ordem de toque dentro da barra.

    `spread` modela o book bid/ask: compra entra em bid+spread; venda fecha
    TP/SL no ask (bid+spread).

    `tp_on_close` (default True) so realiza TP no close — pavio nao basta.
    Alinha melhor com o fill live; SL continua no extreme da barra.

    `min_sl_points` espelha o gate do engine live (pula SL curto demais).

    `risk_percent` sobrescreve o risco do perfil — o portfolio live roda o
    Cycles a 0.5%, metade do que o perfil declara.
    """
    max_pts = max_ca_points if max_ca_points is not None else config.MAX_CA_NORMAL_POINTS
    risk_pct = risk_percent if risk_percent is not None else config.RISK_PERCENT
    min_sl = (
        min_sl_points
        if min_sl_points is not None
        else float(getattr(config, "MIN_SL_POINTS", 0) or 0)
    )
    min_sl_price = min_sl * point if min_sl > 0 else 0.0
    balance = float(deposit)
    out: list[SimTrade] = []

    df = df.copy()
    df["_dt"] = df["time"].apply(lambda t: bar_datetime(int(t)))
    df["_day"] = df["_dt"].dt.date

    for day, group in df.groupby("_day"):
        if group["_dt"].iloc[0].weekday() >= 5:
            continue

        ca_rows = group[group["_dt"].apply(is_ca_bar)]
        if len(ca_rows) < config.CA_BARS:
            continue

        ca_bars = ca_rows.head(config.CA_BARS).to_dict("records")
        state = build_ca_from_bars(ca_bars, day, point, max_pts)
        if state is None:
            continue

        ctx = DayContext(state=state)
        post = group[group["_dt"].apply(is_post_ca)]
        be = _BeTracker()

        for _, row in post.iterrows():
            r = row.to_dict()
            hist = df[df["time"] <= int(r["time"])].tail(96)
            from cycles_bot.volatility import vol_guard_allows_offline

            be.maybe_move_sl(ctx.open_trade, be_ratio, point)

            try_form_c1_on_close(ctx.state, float(r["close"]))
            # vol guard veta abrir posicao nova; saida de trade ja aberto conta
            # normalmente — antes o fechamento era executado e jogado fora
            opened_before = ctx.open_trade
            if vol_guard_allows_offline(r, hist):
                try_open_trade(ctx, r)
            if ctx.open_trade is not None and ctx.open_trade is not opened_before:
                if (
                    min_sl_price > 0
                    and abs(ctx.open_trade.entry - ctx.open_trade.sl) < min_sl_price
                ):
                    # mesmo gate do engine live — nao abre SL absurdo
                    ctx.state.trades_today = max(0, ctx.state.trades_today - 1)
                    ctx.open_trade = None
                elif spread > 0 and ctx.open_trade.direction == "buy":
                    # live preenche no ask; OHLC e bid
                    ctx.open_trade.entry += spread
            # risco inicial precisa sobreviver ao BE: depois que o SL vai para o
            # entry, abs(entry - sl) vira o buffer e inflaria o RR do trade
            risk_closed = be.initial_risk_of(ctx.open_trade)
            if risk_closed is None and ctx.open_trade is not None:
                risk_closed = abs(ctx.open_trade.entry - ctx.open_trade.sl)
            closed = close_or_manage(
                ctx, r, day, spread=spread, tp_on_close=tp_on_close
            )
            # virada aberta no mesmo bar tambem respeita min_sl + ask
            if ctx.open_trade is not None and closed is not None:
                if (
                    min_sl_price > 0
                    and abs(ctx.open_trade.entry - ctx.open_trade.sl) < min_sl_price
                ):
                    ctx.state.trades_today = max(0, ctx.state.trades_today - 1)
                    ctx.open_trade = None
                elif spread > 0 and ctx.open_trade.direction == "buy":
                    ctx.open_trade.entry += spread
            risk_extra = be.initial_risk_of(ctx.open_trade)
            if risk_extra is None and ctx.open_trade is not None:
                risk_extra = abs(ctx.open_trade.entry - ctx.open_trade.sl)
            extra = (
                close_or_manage(ctx, r, day, spread=spread, tp_on_close=tp_on_close)
                if ctx.open_trade and closed
                else None
            )
            be.follow(ctx.open_trade)
            be.observe(ctx.open_trade, r)
            for item, risk0 in ((closed, risk_closed), (extra, risk_extra)):
                if not item:
                    continue
                risk = risk0 if risk0 and risk0 > 0 else abs(item.entry - item.sl)
                if risk <= 0:
                    risk = ctx.state.ca_size_price
                risk_usd = balance * (risk_pct / 100.0)
                rr = item.pnl_price / risk if risk > 0 else 0.0
                pnl_usd = risk_usd * rr
                pnl_pct = pnl_usd / balance if balance > 0 else 0.0
                balance += pnl_usd
                out.append(
                    SimTrade(
                        date=pd.Timestamp(row["_dt"]),
                        direction=item.direction,
                        entry=item.entry,
                        exit=item.exit,
                        pnl_usd=pnl_usd,
                        pnl_percent=pnl_pct,
                        result=item.result,
                        is_virada=item.is_virada,
                        ca_points=state.ca_size_points,
                        fatiado=state.is_fatiado,
                    )
                )

    return out, balance


def trades_to_validation_df(trades: list[SimTrade]) -> pd.DataFrame:
    if not trades:
        return pd.DataFrame(columns=["date", "pnl_usd", "pnl_percent"])
    return pd.DataFrame(
        {
            "date": [t.date for t in trades],
            "pnl_usd": [t.pnl_usd for t in trades],
            "pnl_percent": [t.pnl_percent for t in trades],
        }
    )
