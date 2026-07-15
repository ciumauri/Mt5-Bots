"""GOLD Breakout H1 - LOCKED (grid IS2025 + OOS2026 validado).

NAO ALTERAR. Params: W=18 S=3 RR=3.0 vol=True (grid 96 combos).
"""

import MetaTrader5 as mt5

from breakout_bot.profiles import core

LOCKED = True
STATUS = "producao_exit_mgr"
SYMBOL = "GOLD"
SYMBOLS = ["GOLD"]

VALIDATION = {
    "grid": {"combos": 96, "passed_is_oos": 5, "method": "top5 IS -> OOS 2026"},
    "full_2025_2026": {
        "trades": 24,
        "win_rate": 62.5,
        "net_usd_1pct_10k": 4244.28,
        "max_dd_pct": 2.97,
    },
    "is_2025": {
        "trades": 19,
        "win_rate": 57.9,
        "net_usd": 2829.77,
        "max_dd_pct": 2.97,
    },
    "oos_2026": {
        "trades": 5,
        "win_rate": 80.0,
        "net_usd": 1358.29,
        "max_dd_pct": 2.19,
    },
}

MAGIC_NUMBER = 90004
BOT_VERSION = "Breakout H1 GOLD [LOCKED+BE/trail]"

TIMEFRAME = mt5.TIMEFRAME_H1
WINDOW = 18
SHIFT = 3
RR_RATIO = 3.0
USE_VOLUME_FILTER = True

# Saída: protege float 1R+ (mesmo entry locked; só SL móvel)
USE_EXIT_MANAGER = True
ENABLE_BREAKEVEN = True
BE_RATIO = 1.0
ENABLE_TRAILING = True
TRAILING_AFTER_BE = True
TRAILING_ATR_MULT = 1.5

USE_DYNAMIC_LOT = core.USE_DYNAMIC_LOT
RISK_PERCENT = core.RISK_PERCENT
RISK_BASE_BALANCE = core.RISK_BASE_BALANCE
MIN_LOT = core.MIN_LOT
MAX_LOT = core.MAX_LOT
MAX_TOTAL_POSITIONS = core.MAX_TOTAL_POSITIONS
SLIPPAGE = core.SLIPPAGE
POLL_SECONDS = core.POLL_SECONDS

BACKTEST_RANGE = core.BACKTEST_RANGE
