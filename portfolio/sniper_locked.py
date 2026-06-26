"""Portfólio unificado — snipers locked + lab forward test.

Didi EUR/AUD (90002/3) + Breakout GOLD (90004) + ORB US30 trend H1 (90005)
+ SMC USDJPY locked (90011) + anti_panic lab (90012) + Cycles GOLD A700 (90009)
Risco: 1% nos 4 primeiros; 0.5% SMC (baseline + lab) + Cycles (MC mitigado).
"""

POLL_SECONDS = 5

# Sprint 0 — flatten sexta 21:00 XM; hiberna até domingo 22:00 XM
FORCE_WEEKEND_LIQUIDATION = True

# Heartbeat no terminal a cada N segundos (0 = desligado)
HEARTBEAT_SECONDS = 60

# kind, profile_module, risk_percent
SNIPERS = (
    ("didi", "eurusd_v14_strict", 1.0),
    ("didi", "audusd_v14_strict", 1.0),
    ("breakout", "gold_locked", 1.0),
    ("orb", "us30_trend_h1", 1.0),
    ("smc", "usdjpy_locked", 0.5),  # baseline forward test — magic 90011
    ("smc", "usdjpy_anti_panic", 0.5),  # lab sensor intraday — magic 90012
    ("cycles", "gold_cycles_a700", 0.5),  # forward test lab — MC mitigado
)
