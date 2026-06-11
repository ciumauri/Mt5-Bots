"""Portfólio unificado — 4 snipers locked (NAO ALTERAR).

Didi EURUSD (90002) + Didi AUDUSD (90003) + Breakout GOLD (90004) + ORB US30 (90005)
Risco: 1% por bot | agregado max ~4% se todos stoparem no mesmo dia.
"""

POLL_SECONDS = 5

# Sprint 0 — flatten sexta 21:00 XM; hiberna até domingo 22:00 XM
FORCE_WEEKEND_LIQUIDATION = True

# kind, profile_module, risk_percent
SNIPERS = (
    ("didi", "eurusd_v14_strict", 1.0),
    ("didi", "audusd_v14_strict", 1.0),
    ("breakout", "gold_locked", 1.0),
    ("orb", "us30_locked", 1.0),
)
