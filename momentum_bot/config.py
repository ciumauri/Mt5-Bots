"""Parâmetros locked da estratégia Momentum (curso DHI)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(__file__).resolve().parent / "data"
REPORTS_DIR = ROOT / "Reports"

LOOKBACK_MONTHS = 12
HOLDING_MONTHS = 1
TOP_N = 10
RETURN_CAP = 0.75

START_DATE = "2005-01-01"
END_DATE = "2025-08-31"

BENCHMARK = "SPY"
EXCHANGE = "NYSE"

INITIAL_CAPITAL = 100_000.0
COMMISSION_PER_TRADE = 0.0
SLIPPAGE_BPS = 10.0
RANDOM_SEED = 42

PKL_DAILY = DATA_DIR / "df_prices_daily.pkl"
PKL_MONTHLY = DATA_DIR / "df_prices_monthly.pkl"
PKL_TOP_ETFS = DATA_DIR / "top_etfs_monthly.pkl"
TRADES_LOG = DATA_DIR / "trades_log.txt"

DECILE_LOOKBACKS = (1, 3, 6, 9, 12)
