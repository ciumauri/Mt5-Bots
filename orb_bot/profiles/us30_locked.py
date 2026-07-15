"""US30Cash ORB M15 — LOCKED (IS/OOS + stress 4Y validado).

NAO ALTERAR. Params: R15 MARKET_CLOSE RR2.0 vol=True.
Grid STOP_ORDER rejeitado (OOS negativo).
"""

from orb_bot.profiles import core

LOCKED = True
STATUS = "producao_validada"

VALIDATION = {
    "is_2025": {
        "trades": 233,
        "win_rate": 43.8,
        "net_usd_1pct_10k": 958.78,
        "max_dd_pct": 8.60,
    },
    "oos_2026": {
        "trades": 90,
        "win_rate": 44.4,
        "net_usd": 896.59,
        "max_dd_pct": 9.28,
    },
    "full_4y": {
        "trades": 914,
        "win_rate": 43.0,
        "net_usd_1pct_10k": 1896.22,
        "max_dd_pct": 13.61,
    },
    "yearly_2025_2026": {"net_usd": 1856.37, "note": "regime forte NY open"},
}

MAGIC_NUMBER = 90005
SYMBOL = "US30Cash"
SYMBOLS = [SYMBOL]
BOT_VERSION = "ORB M15 US30Cash [LOCKED]"

RANGE_MINUTES = 15
ENTRY_TYPE = "MARKET_CLOSE"
PAYOFF_RR = 2.0
USE_VOLUME_FILTER = True

TIMEFRAME = core.TIMEFRAME
BOX_OPEN_HOUR = core.BOX_OPEN_HOUR
BOX_OPEN_MINUTE = core.BOX_OPEN_MINUTE
ENTRY_DEADLINE_HOUR = core.ENTRY_DEADLINE_HOUR
ENTRY_DEADLINE_MINUTE = core.ENTRY_DEADLINE_MINUTE
EOD_HOUR = core.EOD_HOUR
EOD_MINUTE = core.EOD_MINUTE
VOLUME_LOOKBACK = core.VOLUME_LOOKBACK
NARROW_BOX_POINTS = core.NARROW_BOX_POINTS
MIN_BOX_POINTS = getattr(core, "MIN_BOX_POINTS", 0.0)
MAX_BOX_POINTS = 0.0
BREAKOUT_BUFFER_POINTS = 0.0
SL_MODE = "mid"

USE_DYNAMIC_LOT = core.USE_DYNAMIC_LOT
RISK_PERCENT = core.RISK_PERCENT
RISK_BASE_BALANCE = core.RISK_BASE_BALANCE
MIN_LOT = core.MIN_LOT
MAX_LOT = core.MAX_LOT
MAX_TOTAL_POSITIONS = core.MAX_TOTAL_POSITIONS
MAX_TRADES_PER_DAY = core.MAX_TRADES_PER_DAY
SLIPPAGE = core.SLIPPAGE
POLL_SECONDS = core.POLL_SECONDS
BACKTEST_RANGE = core.BACKTEST_RANGE
