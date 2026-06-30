"""Perfil Momentum XM — rotação em símbolos do MT5 (export JSON para EA MQL5)."""

from pathlib import Path

from momentum_bot import config as core
from momentum_bot.universe_xm import DEFAULT_BENCHMARK, all_symbols

PROFILE_NAME = "xm_rotation"
DATA_SOURCE = "mt5"

SYMBOLS = all_symbols()
BENCHMARK = DEFAULT_BENCHMARK
BOT_VERSION = "Momentum XM Rotation [MT5 -> EA JSON]"

LOOKBACK_MONTHS = 12
HOLDING_MONTHS = 3
HOLDING_MONTHS_LAB = 1
TOP_N = 5  # universo ~11 símbolos XM
RETURN_CAP = 0.75

START_DATE = "2018-01-01"
END_DATE = core.END_DATE

INITIAL_CAPITAL = 10_000.0
COMMISSION_PER_TRADE = 0.0  # EA MQL5 aplica spread/comissão real
SLIPPAGE_BPS = 10.0
RANDOM_SEED = 42

MAGIC_NUMBER = 90017  # reservado EA momentum XM (fora da frota sniper)

# Export para o terminal MT5 (EA lê momentum_target.json)
EA_JSON_NAME = "momentum_target.json"
REPORTS_DIR = core.REPORTS_DIR
DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "xm"
PKL_DAILY = DATA_DIR / "df_prices_daily.pkl"
PKL_MONTHLY = DATA_DIR / "df_prices_monthly.pkl"
PKL_TOP_ETFS = DATA_DIR / "top_symbols_monthly.pkl"
TRADES_LOG = DATA_DIR / "trades_log.txt"

DECILE_LOOKBACKS = core.DECILE_LOOKBACKS
