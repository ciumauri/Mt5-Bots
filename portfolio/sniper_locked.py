"""Portfólio unificado — 5 snipers locked.

Didi EURUSD (90002) + Didi AUDUSD (90003) + Breakout GOLD (90004)
+ ORB US30 trend H1 (90005) + SMC USDJPY hybrid (90011)
Risco: 1% nos 4 primeiros, 0.5% SMC | agregado max ~4.5% se todos stoparem no mesmo dia.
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
    ("orb", "us30_trend_h1", 1.0),  # lab: filtro EMA21 H1 (forward test demo)
    ("smc", "usdjpy_locked", 0.5),
)
