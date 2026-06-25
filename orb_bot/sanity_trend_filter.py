"""Sanity check: filtro macro H1 no dia do whipsaw (25/06/2026).

  ./run.sh orb_bot/sanity_trend_filter.py
  ./run.sh orb_bot/sanity_trend_filter.py 2026-06-25
"""

import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import MetaTrader5 as mt5

from mt5_connect import connect_mt5
from orb_bot import config
from orb_bot.helpers import bar_datetime, get_rates, macro_trend, minutes_of_day
from orb_bot.profiles import apply, load

apply(load("us30_trend_h1"))
connect_mt5()

day = sys.argv[1] if len(sys.argv) > 1 else "2026-06-25"
y, m, d = map(int, day.split("-"))
symbol = config.SYMBOL
start = datetime(y, m, d, 0, 0)
end = datetime(y, m, d, 23, 59)

rates = mt5.copy_rates_range(symbol, mt5.TIMEFRAME_M15, start, end)
if rates is None:
    raise SystemExit(f"Sem dados M15: {mt5.last_error()}")

box_start = minutes_of_day(config.BOX_OPEN_HOUR, config.BOX_OPEN_MINUTE)
box_high = box_low = None
entry_start = box_start + config.RANGE_MINUTES

print(f"=== SANITY TREND FILTER | {day} | {symbol} ===")
print(f"EMA{config.MACRO_TREND_EMA_SPAN} H1 | filtro={'ON' if config.USE_MACRO_TREND_FILTER else 'OFF'}\n")

for r in rates:
    dt = bar_datetime(int(r["time"]))
    bm = minutes_of_day(dt.hour, dt.minute)
    note = ""
    if bm == box_start:
        box_high = float(r["high"])
        box_low = float(r["low"])
        note = " [BOX R15]"
    elif box_high and bm >= entry_start:
        close = float(r["close"])
        if close > box_high:
            note = " breakout UP"
        elif close < box_low:
            note = " breakout DOWN"

    if note:
        trend = macro_trend(mt5, symbol, as_of=dt)
        blocked = ""
        if "breakout DOWN" in note and trend == "BULLISH":
            blocked = " -> SELL BLOQUEADO"
        elif "breakout UP" in note and trend == "BEARISH":
            blocked = " -> BUY BLOQUEADO"
        elif "breakout" in note:
            blocked = " -> sinal permitido"
        print(
            f"{dt:%H:%M} C={r['close']:.2f} macro={trend}{note}{blocked}"
        )

if box_high:
    print(f"\nBox: hi={box_high:.2f} lo={box_low:.2f}")

mt5.shutdown()
