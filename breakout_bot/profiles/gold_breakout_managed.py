"""GOLD Breakout H1 — lab gestão de saída (BE + trailing opcional).

Fork exploratório: mesma entrada do grid vol-guard + ExitManager ativo.
NAO ALTERAR gold_locked. Magic isolado para forward test.
"""

import MetaTrader5 as mt5

from breakout_bot.profiles import core

LOCKED = False
STATUS = "exploracao_exit_manager"
SYMBOL = "GOLD"
SYMBOLS = ["GOLD"]

MAGIC_NUMBER = 90015
BOT_VERSION = "Breakout H1 GOLD [managed lab]"

TIMEFRAME = mt5.TIMEFRAME_H1
WINDOW = 18
SHIFT = 3
RR_RATIO = 3.0

USE_VOLUME_FILTER = True
VOL_SPIKE_MIN = 1.5
ATR_PERIOD = 14
ATR_CEILING_RATIO = 1.25
MIN_RANGE_ATR_MULT = 0.0

# Camada 2 — gestão de saída (fase 1: BE; fase 2: trailing H1)
USE_EXIT_MANAGER = True
ENABLE_BREAKEVEN = True
BE_RATIO = 1.0
ENABLE_TRAILING = False
TRAILING_ATR_MULT = 1.0
TRAILING_AFTER_BE = True

USE_DYNAMIC_LOT = core.USE_DYNAMIC_LOT
RISK_PERCENT = core.RISK_PERCENT
RISK_BASE_BALANCE = core.RISK_BASE_BALANCE
MIN_LOT = core.MIN_LOT
MAX_LOT = core.MAX_LOT
MAX_TOTAL_POSITIONS = core.MAX_TOTAL_POSITIONS
SLIPPAGE = core.SLIPPAGE
POLL_SECONDS = core.POLL_SECONDS

BACKTEST_RANGE = core.BACKTEST_RANGE
