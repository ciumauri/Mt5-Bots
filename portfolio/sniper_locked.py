"""Portfólio unificado — snipers locked + lab forward test.

Didi EUR/AUD (90002/3) + Breakout GOLD (90004) + Breakout GOLD BE lab (90016)
+ ORB US30 anti-whip (90005) + SMC USDJPY locked (90011) + anti_panic lab (90012)
+ Cycles GOLD v2 vol-guard (90015) + Momentum XM broad (90017)
+ HA Trend D1 Heiken Ashi (90018) — descomente em SNIPERS para ativar
Risco: 1% nos 4 primeiros locked; 0.5% nos labs (SMC, Cycles, Breakout BE).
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
    ("breakout", "gold_locked_be", 0.5),  # lab BE @ 2R — magic 90016
    ("orb", "us30_anti_whip", 1.0),  # anti-whip: SL extreme + min/max box + EMA50
    ("smc", "usdjpy_locked", 0.5),  # baseline forward test — magic 90011
    ("smc", "usdjpy_anti_panic", 0.5),  # lab sensor intraday — magic 90012
    ("cycles", "gold_cycles_v2", 0.5),  # vol-guard spike 1.5× + ATR 1.25× — magic 90015
    ("momentum", "xm_broad", 1.0),  # rotação top-10 trimestral — magic 90017
    # ("ha_trend", "us30_d1_exploratory", 0.5),  # Heiken Ashi D1 — magic 90018
)
