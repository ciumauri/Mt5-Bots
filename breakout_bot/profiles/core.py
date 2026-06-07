"""Parametros compartilhados Breakout Bot."""

import MetaTrader5 as mt5

USE_DYNAMIC_LOT = True
RISK_PERCENT = 1.0
RISK_BASE_BALANCE = 10000.0
MIN_LOT = 0.01
MAX_LOT = 2.0
MAX_TOTAL_POSITIONS = 1
SLIPPAGE = 100
POLL_SECONDS = 5

BACKTEST_RANGE = {
    "timeframe": "H1",
    "start_date": "01.01.2025",
    "end_date": "01.06.2026 00:00",
    "modelling": "Open price only",
    "leverage": "1:100",
    "deposit": 10000,
}
