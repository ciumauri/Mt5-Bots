"""Parametros de estrategia v1.4 Strict H1 (compartilhados entre pares)."""

import MetaTrader5 as mt5

TIMEFRAME = mt5.TIMEFRAME_H1
SMA_FAST = 3
SMA_MID = 8
SMA_SLOW = 20

CROSS_LOOKBACK = 1
COMPRESSION_BARS = 1
COMPRESSION_MAX_PIPS = 25
REQUIRE_MAS_IN_CANDLE = True
USE_ADX_FILTER = False
ADX_PERIOD = 14
ADX_MIN = 20

ATR_PERIOD = 14
ATR_SL_MULT = 1.5
RR_RATIO = 2.0
ENABLE_BREAKEVEN = True
BE_RATIO = 1.0
ENABLE_TRAILING = True
TRAILING_ATR_MULT = 1.0
TRAILING_AFTER_BE = True

USE_DYNAMIC_LOT = True
RISK_PERCENT = 1.0
RISK_BASE_BALANCE = 10000.0
MIN_LOT = 0.01
MAX_LOT = 2.00
MAX_POSITIONS_PER_SYMBOL = 1
MAX_TOTAL_POSITIONS = 1

SLIPPAGE = 100
POLL_SECONDS = 5

BACKTEST_RANGE = {
    "start_date": "01.01.2025",
    "end_date": "01.06.2026 00:00",
    "modelling": "Open price only",
    "leverage": "1:100",
    "deposit": 10000,
}
