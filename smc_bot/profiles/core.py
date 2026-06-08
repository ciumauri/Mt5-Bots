"""Parametros compartilhados SMC Sniper v1.0 — piloto EURUSD M15."""

try:
    import MetaTrader5 as mt5

    TIMEFRAME = mt5.TIMEFRAME_M15
    TIMEFRAME_CTX = mt5.TIMEFRAME_D1
except ImportError:
    TIMEFRAME = 15
    TIMEFRAME_CTX = 16408

SYMBOL = "EURUSD"
SYMBOLS = [SYMBOL]
POINT = 0.00001
SPREAD_PADDING = 2  # multiplicador de point acima/abaixo do pavio do sweep

USE_DYNAMIC_LOT = True
RISK_PERCENT = 1.0
RISK_BASE_BALANCE = 10000.0
MIN_LOT = 0.01
MAX_LOT = 2.0
MAX_TOTAL_POSITIONS = 1
MAX_TRADES_PER_DAY = 1
SLIPPAGE = 20
POLL_SECONDS = 5

MAGIC_NUMBER = 90006
BOT_VERSION = "SMC Sniper v1.2 EURUSD [TUNING IS2025]"

# TIMEFRAME definido acima (mt5.TIMEFRAME_M15 ou 15 offline)

# Alvo (Aula 038) — RR fixo dentro da killzone
USAR_ALVO_ESTRUTURAL = False
TARGET_RR = 2.0

# FVG / displacement (Aulas 030-031, 066)
MIN_BODY_RATIO = 0.65
MIN_BODY_POINTS = 0.0
MIN_FVG_PIPS = 3.0
REQUIRE_DISPLACEMENT = True
SIMULATE_HL_EXITS = True

# Killzones (Aulas 061-063) — Londres + NY
ACEITA_LONDON = True
ACEITA_NY = True

BACKTEST_RANGE = {
    "timeframe": "M15",
    "start_date": "01.01.2025",
    "end_date": "31.12.2025 23:59",
    # M1 indisponivel na XM demo; fills/TP/SL simulados via H/L M15 no engine
    "modelling": "Open price only",
    "leverage": "1:100",
    "deposit": 10000,
}
