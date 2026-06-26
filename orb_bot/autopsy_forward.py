"""Autópsia forward ORB US30 — deals MT5 + reconstrução do caixote."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import MetaTrader5 as mt5
import pandas as pd

from mt5_connect import connect_mt5
from orb_bot import config
from orb_bot.helpers import bar_datetime, calc_volume, macro_trend, minutes_of_day
from orb_bot.profiles import apply, load

POSITIONS = (781064689, 783865979, 785602418)
SYMBOL = "US30Cash"


def fetch_box(session_date) -> dict | None:
    start = datetime(session_date.year, session_date.month, session_date.day, 0, 0)
    end = start + timedelta(days=1)
    rates = mt5.copy_rates_range(SYMBOL, mt5.TIMEFRAME_M15, start, end)
    if rates is None:
        return None
    df = pd.DataFrame(rates)
    box_start = minutes_of_day(config.BOX_OPEN_HOUR, config.BOX_OPEN_MINUTE)
    box_row = None
    for _, row in df.iterrows():
        bdt = bar_datetime(int(row["time"]))
        bm = minutes_of_day(bdt.hour, bdt.minute)
        if bm == box_start:
            box_row = row
            break
    if box_row is None:
        return None
    hi, lo = float(box_row["high"]), float(box_row["low"])
    mid = (hi + lo) / 2.0
    box_size = hi - lo
    return {
        "hi": hi,
        "lo": lo,
        "mid": mid,
        "size": box_size,
        "narrow": box_size < config.NARROW_BOX_POINTS,
        "box_bar": bar_datetime(int(box_row["time"])),
    }


def sl_tp(direction: str, entry: float, box: dict) -> tuple[float, float, float]:
    if box["narrow"]:
        sl = box["lo"] if direction == "buy" else box["hi"]
    else:
        sl = box["mid"]
    risk = abs(entry - sl)
    if direction == "buy":
        tp = entry + risk * config.PAYOFF_RR
    else:
        tp = entry - risk * config.PAYOFF_RR
    return sl, tp, risk


def main() -> None:
    apply(load("us30_trend_h1"))
    connect_mt5()
    mt5.symbol_select(SYMBOL, True)
    bal = float(mt5.account_info().balance)

    print("=== ORB US30 AUTOPSY — deals MT5 ===\n")
    net = 0.0

    for pos_id in POSITIONS:
        deals = mt5.history_deals_get(position=pos_id)
        if not deals:
            print(f"pos {pos_id}: sem deals\n")
            continue

        deals = sorted(deals, key=lambda d: d.time)
        d_in = next(d for d in deals if d.entry == 0)
        d_out = [d for d in deals if d.entry == 1][-1]
        direction = "BUY" if d_in.type == 0 else "SELL"
        entry_dt = datetime.fromtimestamp(d_in.time, tz=timezone.utc).replace(tzinfo=None)
        exit_dt = datetime.fromtimestamp(d_out.time, tz=timezone.utc).replace(tzinfo=None)
        session = entry_dt.date()
        box = fetch_box(session)
        entry = float(d_in.price)
        exit_p = float(d_out.price)
        profit = sum(d.profit + d.commission + d.swap for d in deals)
        net += profit

        reason_map = {3: "EXPERT", 4: "SL", 5: "TP"}
        exit_reason = reason_map.get(d_out.reason, str(d_out.reason))

        print(f"--- position {pos_id} | {session} | {direction} ---")
        print(f"  entry: {entry_dt} @ {entry:.2f} vol={d_in.volume}")
        print(
            f"  exit:  {exit_dt} @ {exit_p:.2f} P&L={profit:+.2f} "
            f"type={exit_reason} comment={d_out.comment!r}"
        )

        box_start = minutes_of_day(config.BOX_OPEN_HOUR, config.BOX_OPEN_MINUTE)
        entry_start = box_start + config.RANGE_MINUTES
        bm = minutes_of_day(entry_dt.hour, entry_dt.minute)
        delay_min = bm - entry_start
        print(
            f"  timing: caixote 16:30-16:45 | 1a vela entrada 16:45 | "
            f"disparo {entry_dt.hour:02d}:{entry_dt.minute:02d}:{entry_dt.second:02d} "
            f"(+{delay_min}min {entry_dt.second}s vs abertura janela 16:45)"
        )

        if box:
            dir_l = direction.lower()
            exp_sl, exp_tp, risk_pts = sl_tp(dir_l, entry, box)
            trend = macro_trend(mt5, SYMBOL, as_of=entry_dt)
            exp_vol = calc_volume(mt5, SYMBOL, risk_pts, 1.0)
            print(
                f"  box: hi={box['hi']:.2f} lo={box['lo']:.2f} mid={box['mid']:.2f} "
                f"size={box['size']:.1f}pts narrow={box['narrow']}"
            )
            print(f"  EMA21 H1 @ entry: {trend} (filtro direcional — SL vem do mid do caixote)")
            print(f"  SL/TP teoricos: sl={exp_sl:.2f} tp={exp_tp:.2f} risk={risk_pts:.2f}pts RR={config.PAYOFF_RR}")

            orders = mt5.history_orders_get(position=pos_id)
            if orders:
                o = sorted(orders, key=lambda x: x.time_setup)[0]
                print(
                    f"  ordem MT5: sl={o.sl:.2f} tp={o.tp:.2f} "
                    f"setup={datetime.fromtimestamp(o.time_setup, tz=timezone.utc).replace(tzinfo=None)}"
                )
                print(f"  delta SL={abs(o.sl - exp_sl):.2f}pts delta TP={abs(o.tp - exp_tp):.2f}pts")
                mpp = mt5.order_calc_profit(d_in.type, SYMBOL, 1.0, entry, o.sl)
                risk_usd = abs(mpp) * d_in.volume if mpp else 0.0
                print(
                    f"  risco: ~${risk_usd:.2f} ({risk_usd / bal * 100:.2f}% saldo) | "
                    f"vol enviado={d_in.volume} vol_calc={exp_vol:.2f}"
                )

            trates = mt5.copy_rates_range(
                SYMBOL, mt5.TIMEFRAME_M1, entry_dt - timedelta(minutes=5), exit_dt + timedelta(minutes=5)
            )
            if trates is not None and len(trates):
                tdf = pd.DataFrame(trates)
                if direction == "BUY":
                    mfe = float(tdf["high"].max()) - entry
                    mae = entry - float(tdf["low"].min())
                else:
                    mfe = entry - float(tdf["low"].min())
                    mae = float(tdf["high"].max()) - entry
                print(
                    f"  M1 excursion: MFE={mfe:.1f}pts MAE={mae:.1f}pts "
                    f"duracao={(exit_dt - entry_dt).total_seconds() / 60:.0f}min"
                )
        print()

    print(f"NET ORB (3 trades): {net:+.2f}")


if __name__ == "__main__":
    main()
    mt5.shutdown()
