"""USDJPY SMC Sniper M15 — variante lab anti-pânico (BoJ / carry-unwind).

Fork exploratório de usdjpy_locked com:
  - Bloqueio de entrada quando ATR D1 >= mediana histórica (ratio >= 1.0)
  - Cap de lote por volatilidade real (piso de SL para sizing + scale-down)

NAO ALTERAR usdjpy_locked. Rodar IS/OOS antes de qualquer promoção.
"""

from smc_bot.profiles import core

LOCKED = False
STATUS = "exploracao_anti_panic"

MAGIC_NUMBER = 90012
SYMBOL = "USDJPY"
SYMBOLS = [SYMBOL]
POINT = 0.001
SPREAD_PADDING = 2

TIMEFRAME = core.TIMEFRAME
TIMEFRAME_CTX = core.TIMEFRAME_CTX

USE_DYNAMIC_LOT = core.USE_DYNAMIC_LOT
RISK_PERCENT = 0.5
RISK_BASE_BALANCE = core.RISK_BASE_BALANCE
MIN_LOT = core.MIN_LOT
MAX_LOT = core.MAX_LOT
MAX_TOTAL_POSITIONS = core.MAX_TOTAL_POSITIONS
MAX_TRADES_PER_DAY = core.MAX_TRADES_PER_DAY
SLIPPAGE = core.SLIPPAGE
POLL_SECONDS = core.POLL_SECONDS

BOT_VERSION = "SMC Sniper v1.0 USDJPY M15 [anti-panic lab]"

USAR_ALVO_ESTRUTURAL = False
TARGET_RR = 3.0

MIN_BODY_RATIO = 0.55
MIN_BODY_POINTS = 0.0
MIN_FVG_PIPS = 5.0
REQUIRE_DISPLACEMENT = core.REQUIRE_DISPLACEMENT
SIMULATE_HL_EXITS = core.SIMULATE_HL_EXITS

ACEITA_LONDON = False
ACEITA_NY = True

USE_STRUCTURAL_TRAILING = True
USE_REGIME_CONDITIONAL_TRAILING = True
ATR_THRESHOLD_TRAILING = 0.90

ATR_PERIOD = core.ATR_PERIOD
ATR_MEDIAN_LOOKBACK = core.ATR_MEDIAN_LOOKBACK

# --- Anti-pânico: bloqueio intraday (range do dia >= ATR D1 = tiroteio) ---
USE_INTRADAY_PANIC_BLOCK = True
INTRADAY_RANGE_ATR_MULT = 1.0

# --- Anti-pânico: bloqueio de entrada em expansão D1 ---
USE_D1_VOL_ENTRY_BLOCK = True
ATR_THRESHOLD_ENTRY_BLOCK = 1.0

# --- Anti-pânico: cap de lote em volatilidade extrema ---
USE_VOLATILITY_LOT_CAP = True
VOLATILITY_LOT_ATR_FLOOR = 0.50
VOLATILITY_LOT_CAP_RATIO_START = 1.0

BACKTEST_RANGE = core.BACKTEST_RANGE
