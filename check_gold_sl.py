"""Check pontual: SL das posições GOLD 90004/90016 vs gatilho de BE."""

import MetaTrader5 as mt5

if not mt5.initialize(timeout=10000):
    raise SystemExit(f"initialize falhou: {mt5.last_error()}")

tick = mt5.symbol_info_tick("GOLD")
print(f"GOLD bid={tick.bid:.2f} ask={tick.ask:.2f}")

for pos in mt5.positions_get(symbol="GOLD") or []:
    if pos.magic not in (90004, 90016):
        continue
    risk = abs(pos.price_open - pos.sl)
    favor = pos.price_open - tick.ask  # sell
    print(
        f"magic={pos.magic} ticket={pos.ticket} open={pos.price_open:.2f} "
        f"sl={pos.sl:.2f} tp={pos.tp:.2f} | R={risk:.2f} favor={favor:.2f} "
        f"| BE dispara com ask<={pos.price_open - risk:.2f}"
    )

mt5.shutdown()
