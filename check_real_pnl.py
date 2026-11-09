"""PnL real por bot: profit + swap + comissao, reconciliado com o saldo."""

from collections import defaultdict
from datetime import datetime, timedelta, timezone

import MetaTrader5 as mt5

from mt5_connect import connect_mt5
from portfolio.forward_journal import MAGIC_MAP

connect_mt5()
now = datetime.now(timezone.utc)
deals = mt5.history_deals_get(now - timedelta(days=400), now) or []

agg = defaultdict(lambda: {"profit": 0.0, "swap": 0.0, "comm": 0.0, "n": 0})
deposits = 0.0
by_pos = defaultdict(list)

for d in deals:
    if d.type == 2:  # balance/deposito
        deposits += d.profit
        continue
    if d.type not in (0, 1):
        continue
    by_pos[d.position_id].append(d)

for group in by_pos.values():
    group.sort(key=lambda d: d.time)
    ins = [d for d in group if d.entry == 0]
    if not ins:
        continue
    # atribui sempre ao magic da ENTRADA: fechamento manual vem com magic 0
    bot, _ = MAGIC_MAP.get(ins[0].magic, (f"magic{ins[0].magic}", "?"))
    a = agg[bot]
    a["profit"] += sum(d.profit for d in group)
    a["swap"] += sum(d.swap for d in group)
    a["comm"] += sum(d.commission for d in group)
    if any(d.entry == 1 for d in group):
        a["n"] += 1

print(f"Depositos: {deposits:+.2f}")
print(f"{'bot':<14} {'n':>4} {'profit':>10} {'swap':>9} {'comiss':>9} {'REAL':>10}")
print("-" * 60)
tot = 0.0
for bot, a in sorted(agg.items(), key=lambda x: -(x[1]["profit"] + x[1]["swap"] + x[1]["comm"])):
    real = a["profit"] + a["swap"] + a["comm"]
    tot += real
    print(
        f"{bot:<14} {a['n']:>4} {a['profit']:>+10.2f} {a['swap']:>+9.2f} "
        f"{a['comm']:>+9.2f} {real:>+10.2f}"
    )
print("-" * 60)
print(f"{'TOTAL':<14} {'':>4} {'':>10} {'':>9} {'':>9} {tot:>+10.2f}")

ai = mt5.account_info()
print(f"\nSaldo atual={ai.balance:.2f} | esperado={deposits + tot:.2f}")
print(f"Equity={ai.equity:.2f} float={ai.profit:+.2f}")
mt5.shutdown()
