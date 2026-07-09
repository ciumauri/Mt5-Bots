"""US30Cash D1 — Heiken Ashi trend (método Udemy: candle sem pavio).

NAO LOCKED. Validar IS/OOS antes de promover à frota live.
"""

from ha_trend_bot.profiles import core

LOCKED = False
STATUS = "exploratorio"

MAGIC_NUMBER = 90018
SYMBOL = "US30Cash"
SYMBOLS = [SYMBOL]
BOT_VERSION = "HA Trend D1 US30Cash [exploratorio]"

TIMEFRAME = core.TIMEFRAME
HA_LOOKBACK = core.HA_LOOKBACK
WICK_TOLERANCE_POINTS = core.WICK_TOLERANCE_POINTS

PERCENT_SL = core.PERCENT_SL
PERCENT_TP = core.PERCENT_TP
RR_RATIO = core.RR_RATIO

USE_DYNAMIC_LOT = core.USE_DYNAMIC_LOT
FIXED_LOT = core.FIXED_LOT
RISK_PERCENT = core.RISK_PERCENT
RISK_BASE_BALANCE = core.RISK_BASE_BALANCE
MIN_LOT = core.MIN_LOT
MAX_LOT = core.MAX_LOT
MAX_TOTAL_POSITIONS = core.MAX_TOTAL_POSITIONS
SLIPPAGE = core.SLIPPAGE
POLL_SECONDS = core.POLL_SECONDS
BACKTEST_RANGE = core.BACKTEST_RANGE
