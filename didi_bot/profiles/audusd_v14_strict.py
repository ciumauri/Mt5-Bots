"""AUDUSD v1.4 Strict H1 - LOCKED (validado walk-forward).

NAO ALTERAR. Mesmos params v1.4 do EURUSD; edge confirmado IS + OOS.
"""

from didi_bot.profiles import v14_strict_core as core

LOCKED = True
STATUS = "producao_validada"

VALIDATION = {
    "full_2025_2026": {"trades": 18, "win_rate": 55.6, "net_usd_1pct_10k": 901.20, "max_dd_pct": 2.49},
    "is_2025": {"trades": 13, "win_rate": 46.2, "net_usd": 388.34, "max_dd_pct": 1.41},
    "oos_2026": {"trades": 5, "win_rate": 80.0, "net_usd": 496.05, "max_dd_pct": 1.16},
}

MAGIC_NUMBER = 90003
SYMBOLS = ["AUDUSD"]
BOT_VERSION = "v1.4 Strict H1 AUDUSD [LOCKED]"

TIMEFRAME = core.TIMEFRAME
SMA_FAST = core.SMA_FAST
SMA_MID = core.SMA_MID
SMA_SLOW = core.SMA_SLOW
CROSS_LOOKBACK = core.CROSS_LOOKBACK
COMPRESSION_BARS = core.COMPRESSION_BARS
COMPRESSION_MAX_PIPS = core.COMPRESSION_MAX_PIPS
REQUIRE_MAS_IN_CANDLE = core.REQUIRE_MAS_IN_CANDLE
USE_ADX_FILTER = core.USE_ADX_FILTER
ADX_PERIOD = core.ADX_PERIOD
ADX_MIN = core.ADX_MIN
ATR_PERIOD = core.ATR_PERIOD
ATR_SL_MULT = core.ATR_SL_MULT
RR_RATIO = core.RR_RATIO
ENABLE_BREAKEVEN = core.ENABLE_BREAKEVEN
BE_RATIO = core.BE_RATIO
ENABLE_TRAILING = core.ENABLE_TRAILING
TRAILING_ATR_MULT = core.TRAILING_ATR_MULT
TRAILING_AFTER_BE = core.TRAILING_AFTER_BE
USE_DYNAMIC_LOT = core.USE_DYNAMIC_LOT
RISK_PERCENT = core.RISK_PERCENT
RISK_BASE_BALANCE = core.RISK_BASE_BALANCE
MIN_LOT = core.MIN_LOT
MAX_LOT = core.MAX_LOT
MAX_POSITIONS_PER_SYMBOL = core.MAX_POSITIONS_PER_SYMBOL
MAX_TOTAL_POSITIONS = core.MAX_TOTAL_POSITIONS
SLIPPAGE = core.SLIPPAGE
POLL_SECONDS = core.POLL_SECONDS

BACKTEST = {
    "bot_name": "Didi Agulhada v1.4 Strict AUDUSD [LOCKED]",
    "symbols": SYMBOLS,
    "timeframe": "H1",
    **core.BACKTEST_RANGE,
}
