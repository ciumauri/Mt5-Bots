"""Portfólio v1.4 Strict H1 — EURUSD + AUDUSD (locked).

Risco 1% por par (~$100/trade em banca $10k).
Risco agregado maximo se ambos stoparem no mesmo dia: ~2%.
"""

POLL_SECONDS = 5

# profile_name, risk_percent (None = usar o do perfil locked)
PAIRS = (
    ("eurusd_v14_strict", 1.0),
    ("audusd_v14_strict", 1.0),
)
