import MetaTrader5 as mt5

# --- Conta / execução ---
MAGIC_NUMBER = 90002
SLIPPAGE = 100
POLL_SECONDS = 5

# --- Ativos (foco: par mais técnico primeiro) ---
SYMBOLS = ["EURUSD"]

# --- Agulhada do Didi: MMS 3 / 8 / 20 (somente H1) ---
TIMEFRAME = mt5.TIMEFRAME_H1
SMA_FAST = 3
SMA_MID = 8
SMA_SLOW = 20

# --- Entrada v1.4 "Strict" ---
CROSS_LOOKBACK = 1  # momento exato da explosão
COMPRESSION_BARS = 1
COMPRESSION_MAX_PIPS = 25  # só mercado morto antes da agulhada
REQUIRE_MAS_IN_CANDLE = True  # 3 MMS entre high/low do candle de gatilho
USE_ADX_FILTER = False
ADX_PERIOD = 14
ADX_MIN = 20

# --- Saída ---
ATR_PERIOD = 14
ATR_SL_MULT = 1.5
RR_RATIO = 2.0  # TP inicial (teto); trailing protege lucro no caminho
ENABLE_BREAKEVEN = True
BE_RATIO = 1.0  # move SL para entrada ao atingir 1:1 de risco
ENABLE_TRAILING = True
TRAILING_ATR_MULT = 1.0
TRAILING_AFTER_BE = True  # trailing só após breakeven

# --- Risco ---
MAX_POSITIONS_PER_SYMBOL = 1
MAX_TOTAL_POSITIONS = 1
RISK_PERCENT = 0.0
RISK_BASE_BALANCE = 1000.0
FIXED_VOLUME = 0.01
MAX_LOT_SIZE = 0.10

# --- Backtest ---
BACKTEST = {
    "bot_name": "Didi Agulhada v1.4 Strict EURUSD",
    "symbols": SYMBOLS,
    "timeframe": "H1",
    "start_date": "01.01.2025",
    "end_date": "01.06.2026 00:00",
    "modelling": "Open price only",
    "leverage": "1:100",
    "deposit": 1000,
}
