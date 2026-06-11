"""GOLD SMC Sniper M15 — LOCKED (grid IS 2025 combo #2 balanceado).

NAO ALTERAR. Perfil vencedor: body=0.55, fvg=12.0p, RR=2.0.
DNA: alta frequencia institucional (~31 trades/ano IS) com DD contido.
"""

from smc_bot.profiles import core

LOCKED = True
STATUS = "oos_parcial_2026"

VALIDATION = {
    "is_2025": {
        "trades": 31,
        "win_rate": 38.71,
        "net_usd_1pct_10k": 1191.08,
        "max_dd_pct": 5.14,
        "avg_rr": 2.58,
        "note": "grid combo #2 @ 1% risco",
    },
    "oos_2026_jan_jun": {
        "trades": 12,
        "win_rate": 41.7,
        "net_usd_0p5pct_10k": -284.51,
        "max_dd_pct": 1.91,
        "avg_rr": 0.70,
    },
}

MAGIC_NUMBER = 90007
SYMBOL = "GOLD"
SYMBOLS = [SYMBOL]
POINT = 0.01
SPREAD_PADDING = 3

TIMEFRAME = core.TIMEFRAME
TIMEFRAME_CTX = core.TIMEFRAME_CTX

USE_DYNAMIC_LOT = core.USE_DYNAMIC_LOT
RISK_PERCENT = 0.5
RISK_BASE_BALANCE = core.RISK_BASE_BALANCE
MIN_LOT = core.MIN_LOT
MAX_LOT = core.MAX_LOT
MAX_TOTAL_POSITIONS = core.MAX_TOTAL_POSITIONS
MAX_TRADES_PER_DAY = core.MAX_TRADES_PER_DAY
SLIPPAGE = core.SLIPPAGE
POLL_SECONDS = core.POLL_SECONDS

BOT_VERSION = "SMC Sniper v1.0 GOLD M15 [LOCKED]"

USAR_ALVO_ESTRUTURAL = False
TARGET_RR = 2.0

MIN_BODY_RATIO = 0.55
MIN_BODY_POINTS = 0.0
MIN_FVG_PIPS = 12.0
REQUIRE_DISPLACEMENT = core.REQUIRE_DISPLACEMENT
SIMULATE_HL_EXITS = core.SIMULATE_HL_EXITS

ACEITA_LONDON = True
ACEITA_NY = True

USE_REGIME_ADAPTIVE_TP = False
USE_STRUCTURAL_TRAILING = False
USE_REGIME_CONDITIONAL_TRAILING = False

BACKTEST_RANGE = core.BACKTEST_RANGE
