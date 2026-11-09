"""Parametros compartilhados ORB Bot."""

import MetaTrader5 as mt5

USE_DYNAMIC_LOT = True
RISK_PERCENT = 1.0
RISK_BASE_BALANCE = 10000.0
MIN_LOT = 0.01
MAX_LOT = 2.0
MAX_TOTAL_POSITIONS = 1
MAX_TRADES_PER_DAY = 1
SLIPPAGE = 100
POLL_SECONDS = 5

# Sessao NY na XM (servidor EET ~ GMT+3): 09:30 EST = 16:30 servidor
BOX_OPEN_HOUR = 16
BOX_OPEN_MINUTE = 30
ENTRY_DEADLINE_HOUR = 20
ENTRY_DEADLINE_MINUTE = 0
EOD_HOUR = 23
EOD_MINUTE = 0

VOLUME_LOOKBACK = 10
NARROW_BOX_POINTS = 80.0
MIN_BOX_POINTS = 0.0  # 0=off; se caixote < N pts, pula o dia (grid / lab)
MAX_BOX_POINTS = 0.0  # 0=off; se caixote > N pts, pula o dia (abertura explosiva)
BREAKOUT_BUFFER_POINTS = 0.0  # close precisa ultrapassar o box por N pts
CONFIRM_BARS = 1  # fechamentos seguidos fora do box antes de entrar (1=imediato)

# SL: "mid" = meio do caixote (se largo); "extreme" = lado oposto do range
SL_MODE = "mid"

# Filtro de contexto macro (off no locked; ativar em perfil exploratorio)
USE_MACRO_TREND_FILTER = False
MACRO_TREND_TIMEFRAME = mt5.TIMEFRAME_H1
MACRO_TREND_EMA_SPAN = 21
MACRO_TREND_BARS = 50

BACKTEST_RANGE = {
    "timeframe": "M15",
    "start_date": "01.01.2025",
    "end_date": "01.06.2026 00:00",
    "modelling": "Open price only",
    "leverage": "1:100",
    "deposit": 10000,
}

TIMEFRAME = mt5.TIMEFRAME_M15
