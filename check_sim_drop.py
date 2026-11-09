"""Quantos trades o simulador do Cycles descarta quando o vol guard bloqueia."""

from datetime import datetime

import MetaTrader5 as mt5
import pandas as pd

from cycles_bot import config
from cycles_bot.helpers import bar_datetime
from cycles_bot.profiles import apply, load
from cycles_bot.strategy import (
    DayContext,
    build_ca_from_bars,
    close_or_manage,
    is_ca_bar,
    is_post_ca,
    try_form_c1_on_close,
    try_open_trade,
)
from cycles_bot.volatility import vol_guard_allows_offline
from mt5_connect import connect_mt5

apply(load("gold_cycles_v2"))
connect_mt5()
mt5.symbol_select("GOLD", True)
point = float(mt5.symbol_info("GOLD").point)
rates = mt5.copy_rates_range(
    "GOLD", config.TIMEFRAME, datetime(2025, 1, 1), datetime(2026, 11, 1)
)
mt5.shutdown()

df = pd.DataFrame(rates)
df["_dt"] = df["time"].apply(lambda t: bar_datetime(int(t)))
df["_day"] = df["_dt"].dt.date

contados: list[float] = []
descartados: list[float] = []

for day, group in df.groupby("_day"):
    if group["_dt"].iloc[0].weekday() >= 5:
        continue
    ca_rows = group[group["_dt"].apply(is_ca_bar)]
    if len(ca_rows) < config.CA_BARS:
        continue
    state = build_ca_from_bars(
        ca_rows.head(config.CA_BARS).to_dict("records"), day, point,
        config.MAX_CA_NORMAL_POINTS,
    )
    if state is None:
        continue

    ctx = DayContext(state=state)
    for _, row in group[group["_dt"].apply(is_post_ca)].iterrows():
        r = row.to_dict()
        hist = df[df["time"] <= int(r["time"])].tail(96)
        try_form_c1_on_close(ctx.state, float(r["close"]))
        if not vol_guard_allows_offline(r, hist):
            perdido = close_or_manage(ctx, r, day)
            if perdido:
                descartados.append(perdido.pnl_price)
            continue
        try_open_trade(ctx, r)
        closed = close_or_manage(ctx, r, day)
        extra = close_or_manage(ctx, r, day) if ctx.open_trade and closed else None
        for item in (closed, extra):
            if item:
                contados.append(item.pnl_price)

c, d = pd.Series(contados), pd.Series(descartados)
print(f"Contados    : {len(c):>4} trades | soma_price={c.sum():+9.2f} | WR={(c > 0).mean():.1%}")
if len(d):
    print(f"DESCARTADOS : {len(d):>4} trades | soma_price={d.sum():+9.2f} | WR={(d > 0).mean():.1%}")
    print(f"\nDescartados sao {len(d) / (len(c) + len(d)):.1%} do total")
    print(f"Soma real incluindo descartados: {c.sum() + d.sum():+.2f} (vs {c.sum():+.2f} reportado)")
else:
    print("Nenhum trade descartado.")
