"""Probe: horário XM + tradeabilidade dos alvos Momentum."""

from datetime import datetime, timezone

import MetaTrader5 as mt5

from mt5_connect import connect_mt5
from momentum_bot.helpers import is_symbol_tradeable, quote_age_seconds

connect_mt5()
now = datetime.now(timezone.utc)
print(f"UTC={now.isoformat()} XM_server={mt5.symbol_info_tick('GOLD')}")

ai = mt5.account_info()
print(f"server={ai.server} company={ai.company}")

syms = ["Flex", "Vale", "Google", "BarrickGold", "KinrossGold", "GOLD", "US30Cash"]
for s in syms:
    info = mt5.symbol_info(s)
    if info is None:
        print(f"{s}: NO_INFO")
        continue
    age = quote_age_seconds(mt5, s)
    tradeable = is_symbol_tradeable(mt5, s)
    tick = mt5.symbol_info_tick(s)
    ask = tick.ask if tick else None
    print(
        f"{s}: trade_mode={info.trade_mode} ask={ask} age={age} "
        f"tradeable={tradeable}"
    )

mt5.shutdown()
