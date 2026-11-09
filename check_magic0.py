"""Investiga deals com magic 0 — fechamentos manuais vs entradas de bots."""

from collections import defaultdict
from datetime import datetime, timedelta, timezone

import MetaTrader5 as mt5

from mt5_connect import connect_mt5

connect_mt5()
now = datetime.now(timezone.utc)
deals = [d for d in (mt5.history_deals_get(now - timedelta(days=400), now) or [])
         if d.type in (0, 1)]

by_pos = defaultdict(list)
for d in deals:
    by_pos[d.position_id].append(d)

print(f"{'abertura':<17} {'symbol':<18} {'mag_in':>7} {'mag_out':>7} "
      f"{'profit':>10} {'swap':>8} reason")
print("-" * 88)
for pid, group in sorted(by_pos.items(), key=lambda x: min(g.time for g in x[1])):
    group.sort(key=lambda d: d.time)
    ins = [d for d in group if d.entry == 0]
    outs = [d for d in group if d.entry == 1]
    if not outs:
        continue
    mag_in = ins[0].magic if ins else -1
    mag_out = outs[-1].magic
    if mag_in == mag_out:
        continue  # so os descasados
    t = datetime.fromtimestamp(group[0].time, tz=timezone.utc)
    prof = sum(d.profit for d in outs)
    swap = sum(d.swap for d in group)
    print(
        f"{t:%Y-%m-%d %H:%M}  {group[0].symbol:<18} {mag_in:>7} {mag_out:>7} "
        f"{prof:>+10.2f} {swap:>+8.2f} {outs[-1].reason}"
    )

mt5.shutdown()
