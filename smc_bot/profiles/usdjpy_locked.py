"""USDJPY SMC Sniper M15 — LOCKED (grid IS 2025 combo #1).

NAO ALTERAR. Perfil vencedor: body=0.55, fvg=5.0p, RR=3.0, NY only.
DNA: displacement direcional na abertura NY (~15 trades/ano IS).
"""

from smc_bot.profiles import core

LOCKED = True
STATUS = "hybrid_trailing_homologado"

VALIDATION = {
    "is_2025": {
        "trades": 15,
        "win_rate": 53.33,
        "net_usd_1pct_10k": 2466.00,
        "max_dd_pct": 2.53,
        "avg_rr": 2.75,
        "note": "grid combo #1; checksum backtest_oos is2025 OK",
    },
    "oos_2026_jan_jun": {
        "trades": 2,
        "win_rate": 0.0,
        "net_usd_0p5pct_10k": -7.40,
        "max_dd_pct": 0.00,
        "avg_rr": 0.00,
        "note": "R2b trailing condicional; baseline -264.40",
    },
    "is_2025_r2b_hybrid": {
        "trades": 15,
        "win_rate": 53.33,
        "net_usd_1pct_10k": 2499.00,
        "max_dd_pct": 2.53,
        "avg_rr": 2.78,
    },
}

MAGIC_NUMBER = 90011
SYMBOL = "USDJPY"
SYMBOLS = [SYMBOL]
POINT = 0.001
SPREAD_PADDING = 2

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

BOT_VERSION = "SMC Sniper v1.0 USDJPY M15 [LOCKED HYBRID]"

USAR_ALVO_ESTRUTURAL = False
TARGET_RR = 3.0

MIN_BODY_RATIO = 0.55
MIN_BODY_POINTS = 0.0
MIN_FVG_PIPS = 5.0
REQUIRE_DISPLACEMENT = core.REQUIRE_DISPLACEMENT
SIMULATE_HL_EXITS = core.SIMULATE_HL_EXITS

ACEITA_LONDON = False
ACEITA_NY = True

USE_REGIME_ADAPTIVE_TP = False
USE_STRUCTURAL_TRAILING = True
USE_REGIME_CONDITIONAL_TRAILING = True
ATR_THRESHOLD_TRAILING = 0.90
ATR_PERIOD = core.ATR_PERIOD
ATR_MEDIAN_LOOKBACK = core.ATR_MEDIAN_LOOKBACK

BACKTEST_RANGE = core.BACKTEST_RANGE
