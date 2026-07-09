"""Perfil Momentum XM BROAD — universo liquido scan MT5 (~120 ativos).

NAO ALTERAR sem novo scan + walk-forward.
"""

from pathlib import Path

from momentum_bot import config as core
from momentum_bot.universe_xm import DEFAULT_BENCHMARK, broad_symbols

PROFILE_NAME = "xm_broad"
DATA_SOURCE = "mt5"
LOCKED = True
STATUS = "forward_candidate"

SYMBOLS = broad_symbols(max_total=120)
BENCHMARK = DEFAULT_BENCHMARK
BOT_VERSION = "Momentum XM Broad [live Python]"

LOOKBACK_MONTHS = 12
HOLDING_MONTHS = 3
HOLDING_MONTHS_LAB = 1
TOP_N = 10
RETURN_CAP = 0.75

SLIPPAGE = 100
MIN_LOT = 0.01
MAX_LOT = 50.0
USE_DYNAMIC_LOT = True

# Universo parcial: nao exige 100% dos simbolos em cada mes
MIN_COVERAGE = 0.35
MIN_SYMBOL_MONTHS = 24
UNIVERSE_MAX = 130

START_DATE = "2018-01-01"
END_DATE = core.END_DATE

INITIAL_CAPITAL = 10_000.0
COMMISSION_PER_TRADE = 0.0
SLIPPAGE_BPS = 10.0
RANDOM_SEED = 42

MAGIC_NUMBER = 90017
RISK_PERCENT = 1.0
COMMENT_PREFIX = "MOMENTUM"
MAX_MARGIN_USAGE_PERCENT = 30.0
USE_EMERGENCY_STOP = True
MAX_DRAWDOWN_PER_POSITION_PERCENT = 12.0
USE_ATR_STOP = True
ATR_PERIOD = 14
ATR_SL_MULT = 3.0

REPORTS_DIR = core.REPORTS_DIR
DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "xm_broad"
PKL_DAILY = DATA_DIR / "df_prices_daily.pkl"
PKL_MONTHLY = DATA_DIR / "df_prices_monthly.pkl"
PKL_TOP_ETFS = DATA_DIR / "top_symbols_monthly.pkl"
TRADES_LOG = DATA_DIR / "trades_log.txt"

VALIDATION = {
    "method": "NB2 monthly returns + IS/OOS",
    "universe": "discover_xm scan (~120 liquid XM)",
    "holding_months": 3,
    "top_n": 10,
}

DECILE_LOOKBACKS = core.DECILE_LOOKBACKS
