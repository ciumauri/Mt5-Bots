"""Parâmetros compartilhados — Teoria dos Ciclos."""

import MetaTrader5 as mt5

USE_DYNAMIC_LOT = True
RISK_PERCENT = 1.0
RISK_BASE_BALANCE = 10000.0
MIN_LOT = 0.01
MAX_LOT = 2.0
MAX_TOTAL_POSITIONS = 1
SLIPPAGE = 100
POLL_SECONDS = 5

# Abertura do dia no gráfico XM: 01:00 servidor ≈ 19:00 BR
CA_OPEN_HOUR = 1
CA_OPEN_MINUTE = 0
CA_BARS = 4  # 4 × M15 = 1h de canal de abertura

TIMEFRAME = mt5.TIMEFRAME_M15

# Tamanho do CA em pontos do símbolo (GOLD point=0.01 → 600 pts = $6.00)
MAX_CA_NORMAL_POINTS = 600.0

# Alvo da 1ª entrada (níveis do bloco) e da virada de mão
TARGET_LEVELS_NORMAL = 1
FIRST_TRADE_TP_LEVELS = 1  # override em perfis tp2 (ex.: 2 níveis na 1ª entrada)
TARGET_LEVELS_VIRADA = 2
ALLOW_VIRADA_MAO = True
VIRADA_ONLY_IF_NORMAL = False  # Variante A: sem virada em dia fatiado
MAX_TRADES_PER_DAY = 2

# Filtros vol guard (lab — portado do Breakout GOLD)
USE_VOL_GUARD = False
USE_VOLUME_FILTER = True
VOL_SPIKE_MIN = 1.5
ATR_PERIOD = 14
ATR_CEILING_RATIO = None

BACKTEST_RANGE = {
    "timeframe": "M15",
    "start_date": "01.01.2023",
    "end_date": "31.12.2025 23:59",
    "deposit": 10000,
}
