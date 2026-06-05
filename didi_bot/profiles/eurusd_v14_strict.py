"""EURUSD v1.4 Strict H1 - LOCKED (producao validada).

NAO ALTERAR. Edge confirmado em walk-forward e OOS.
Outros pares: use v14_strict_explore + backtest_symbol.py.
"""

from didi_bot.profiles import v14_strict_core as core

LOCKED = True
STATUS = "producao_validada"

VALIDATION = {
    "full_2025_2026": {"trades": 14, "win_rate": 57.1, "net_usd_1pct_1k": 9.14, "max_dd_pct": 0.04},
    "is_2025": {"trades": 12, "win_rate": 58.3, "net_usd": 5.66},
    "oos_2026": {"trades": 2, "win_rate": 50.0, "net_usd": 3.48},
    "demo_2pct_10k": {"trades": 14, "win_rate": 57.1, "net_usd": 1318.62, "max_dd_pct": 5.06},
}

MAGIC_NUMBER = 90002
SYMBOLS = ["EURUSD"]
BOT_VERSION = "v1.4 Strict H1 EURUSD [LOCKED]"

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
    "bot_name": "Didi Agulhada v1.4 Strict EURUSD [LOCKED]",
    "symbols": SYMBOLS,
    "timeframe": "H1",
    **core.BACKTEST_RANGE,
}
