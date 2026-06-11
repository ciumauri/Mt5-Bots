"""EURUSD SMC Sniper M15 — LOCKED (grid IS 2025 S5).

NAO ALTERAR. Perfil vencedor do grid (body=0.60, fvg=3.0p, RR=2.0).
DNA: sniper de alta seletividade (~15 trades/ano IS).
"""

from smc_bot.profiles import core

LOCKED = True
STATUS = "oos_parcial_2026"

VALIDATION = {
    "is_2025": {
        "trades": 15,
        "win_rate": 40.0,
        "net_usd_1pct_10k": 139.85,
        "max_dd_pct": 2.55,
        "avg_rr": 1.86,
    },
    "oos_2026_jan_jun": {
        "trades": 6,
        "win_rate": 50.0,
        "net_usd_1pct_10k": -23.18,
        "max_dd_pct": 1.84,
        "avg_rr": 0.87,
    },
}

MAGIC_NUMBER = core.MAGIC_NUMBER
SYMBOL = core.SYMBOL
SYMBOLS = core.SYMBOLS
POINT = core.POINT
SPREAD_PADDING = core.SPREAD_PADDING

TIMEFRAME = core.TIMEFRAME
TIMEFRAME_CTX = core.TIMEFRAME_CTX

USE_DYNAMIC_LOT = core.USE_DYNAMIC_LOT
RISK_PERCENT = core.RISK_PERCENT
RISK_BASE_BALANCE = core.RISK_BASE_BALANCE
MIN_LOT = core.MIN_LOT
MAX_LOT = core.MAX_LOT
MAX_TOTAL_POSITIONS = core.MAX_TOTAL_POSITIONS
MAX_TRADES_PER_DAY = core.MAX_TRADES_PER_DAY
SLIPPAGE = core.SLIPPAGE
POLL_SECONDS = core.POLL_SECONDS

BOT_VERSION = "SMC Sniper v1.0 EURUSD M15 [LOCKED]"

USAR_ALVO_ESTRUTURAL = False
TARGET_RR = 2.0

MIN_BODY_RATIO = 0.60
MIN_BODY_POINTS = core.MIN_BODY_POINTS
MIN_FVG_PIPS = 3.0
REQUIRE_DISPLACEMENT = core.REQUIRE_DISPLACEMENT
SIMULATE_HL_EXITS = core.SIMULATE_HL_EXITS

ACEITA_LONDON = True
ACEITA_NY = core.ACEITA_NY

USE_REGIME_ADAPTIVE_TP = False
USE_STRUCTURAL_TRAILING = False
USE_REGIME_CONDITIONAL_TRAILING = False

BACKTEST_RANGE = core.BACKTEST_RANGE
