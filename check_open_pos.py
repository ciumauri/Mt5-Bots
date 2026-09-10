"""Snapshot rápido: saldo + posições abertas."""

import MetaTrader5 as mt5

from mt5_connect import connect_mt5
from portfolio.forward_journal import MAGIC_MAP

connect_mt5()
ai = mt5.account_info()
print(f"Saldo={ai.balance:.2f} Equity={ai.equity:.2f} Float={ai.profit:+.2f}")
pos = mt5.positions_get() or []
print(f"Abertas: {len(pos)}")
for p in sorted(pos, key=lambda x: (x.magic, x.ticket)):
    bot, _ = MAGIC_MAP.get(p.magic, ("?", "?"))
    side = "BUY" if p.type == 0 else "SELL"
    print(
        f"  {bot:<12} magic={p.magic} {p.symbol:<12} {side} "
        f"vol={p.volume} open={p.price_open} sl={p.sl} tp={p.tp} "
        f"profit={p.profit:+.2f}"
    )
mt5.shutdown()
