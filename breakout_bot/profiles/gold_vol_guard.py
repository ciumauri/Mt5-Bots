"""GOLD Breakout H1 — lab vol guard (grid 2024-2026).

Fork exploratório de gold_locked. NAO ALTERAR gold_locked.
Assinatura do grid vencedor: volume spike 2.0× + teto ATR 1.25× mediana H1.

Variante intermediária para WFA: spike 1.5 (comentada abaixo).
"""

import MetaTrader5 as mt5

from breakout_bot.profiles import core

LOCKED = False
STATUS = "exploracao_vol_guard"
SYMBOL = "GOLD"
SYMBOLS = ["GOLD"]

GRID_SOURCE = {
    "period": "2024-2026",
    "vol_spike_min": 2.0,
    "atr_ceiling_ratio": 1.25,
    "net_usd_1pct": 6603.98,
    "profit_factor": 2.33,
    "trades": 62,
    "max_dd_pct": 10.14,
    "vs_locked_net": 3417.0,
}

MAGIC_NUMBER = 90013
BOT_VERSION = "Breakout H1 GOLD [vol-guard lab]"

TIMEFRAME = mt5.TIMEFRAME_H1
WINDOW = 18
SHIFT = 3
RR_RATIO = 3.0

USE_VOLUME_FILTER = True
VOL_SPIKE_MIN = 2.0
ATR_PERIOD = 14
ATR_CEILING_RATIO = 1.25
MIN_RANGE_ATR_MULT = 0.0

USE_DYNAMIC_LOT = core.USE_DYNAMIC_LOT
RISK_PERCENT = core.RISK_PERCENT
RISK_BASE_BALANCE = core.RISK_BASE_BALANCE
MIN_LOT = core.MIN_LOT
MAX_LOT = core.MAX_LOT
MAX_TOTAL_POSITIONS = core.MAX_TOTAL_POSITIONS
SLIPPAGE = core.SLIPPAGE
POLL_SECONDS = core.POLL_SECONDS

BACKTEST_RANGE = core.BACKTEST_RANGE
