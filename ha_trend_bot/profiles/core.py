"""Parâmetros compartilhados Heiken Ashi Trend Bot."""

import MetaTrader5 as mt5

USE_DYNAMIC_LOT = False
FIXED_LOT = 0.01
RISK_PERCENT = 1.0
RISK_BASE_BALANCE = 10000.0
MIN_LOT = 0.01
MAX_LOT = 2.0
MAX_TOTAL_POSITIONS = 1
SLIPPAGE = 100
POLL_SECONDS = 5

# Gestão de risco assimétrica (% do preço de entrada)
PERCENT_SL = 5.0
PERCENT_TP = 15.0
RR_RATIO = PERCENT_TP / PERCENT_SL

# Heiken Ashi
HA_LOOKBACK = 10
WICK_TOLERANCE_POINTS = 2

# Filtro macro (EMA no preço real)
USE_MACRO_TREND_FILTER = False
MACRO_TREND_EMA_SPAN = 200
MACRO_TREND_BARS = 220
MACRO_TREND_TIMEFRAME = None  # None = mesmo TIMEFRAME do sinal

BACKTEST_RANGE = {
    "timeframe": "Daily",
    "start_date": "01.01.2020",
    "end_date": "01.06.2026 00:00",
    "modelling": "Open price only",
    "leverage": "1:100",
    "deposit": 10000,
}

TIMEFRAME = mt5.TIMEFRAME_D1
