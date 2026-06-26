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


def simulate_dataframe(
    df: pd.DataFrame,
    *,
    point: float = 0.01,
    deposit: float = 10_000.0,
    max_ca_points: float | None = None,
) -> tuple[list[SimTrade], float]:
    """Simula todos os dias do DataFrame M15 (colunas OHLC + time)."""
    max_pts = max_ca_points if max_ca_points is not None else config.MAX_CA_NORMAL_POINTS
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

        for _, row in post.iterrows():
            r = row.to_dict()
            hist = df[df["time"] <= int(r["time"])].tail(96)
            from cycles_bot.volatility import vol_guard_allows_offline

            try_form_c1_on_close(ctx.state, float(r["close"]))
            if not vol_guard_allows_offline(r, hist):
                close_or_manage(ctx, r, day)
                continue
            try_open_trade(ctx, r)
            closed = close_or_manage(ctx, r, day)
            extra = close_or_manage(ctx, r, day) if ctx.open_trade and closed else None
            for item in (closed, extra):
                if not item:
                    continue
                risk = abs(item.entry - item.sl)
                if risk <= 0:
                    risk = ctx.state.ca_size_price
                risk_usd = balance * (config.RISK_PERCENT / 100.0)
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
