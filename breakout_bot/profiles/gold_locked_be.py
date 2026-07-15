"""GOLD Breakout H1 — gold_locked + ExitManager (BE @ 1R).

Mesma entrada do perfil de producao; unica diferenca e gestao de saida ativa.
Usar para comparacao apple-to-apple vs gold_locked no backtest_comparative.
"""

import MetaTrader5 as mt5

from breakout_bot.profiles import core

LOCKED = False
STATUS = "exploracao_be_trail"
SYMBOL = "GOLD"
SYMBOLS = ["GOLD"]

MAGIC_NUMBER = 90016
BOT_VERSION = "Breakout H1 GOLD [locked+BE1R+trail lab]"

TIMEFRAME = mt5.TIMEFRAME_H1
WINDOW = 18
SHIFT = 3
RR_RATIO = 3.0
USE_VOLUME_FILTER = True

USE_EXIT_MANAGER = True
ENABLE_BREAKEVEN = True
BE_RATIO = 1.0
ENABLE_TRAILING = True
TRAILING_AFTER_BE = True
TRAILING_ATR_MULT = 1.5

USE_DYNAMIC_LOT = core.USE_DYNAMIC_LOT
RISK_PERCENT = core.RISK_PERCENT
RISK_BASE_BALANCE = core.RISK_BASE_BALANCE
MIN_LOT = core.MIN_LOT
MAX_LOT = core.MAX_LOT
MAX_TOTAL_POSITIONS = core.MAX_TOTAL_POSITIONS
SLIPPAGE = core.SLIPPAGE
POLL_SECONDS = core.POLL_SECONDS

BACKTEST_RANGE = core.BACKTEST_RANGE
