"""Parâmetros locked da estratégia Momentum (curso DHI + validação repo)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(__file__).resolve().parent / "data"
REPORTS_DIR = ROOT / "Reports"

LOOKBACK_MONTHS = 12
# Rebalance trimestral — validado NB3 (nov/2018–jun/2026): melhor que mensal
# em $10k–$100k com $1/trade (menos turnover, alpha líquido maior).
HOLDING_MONTHS = 3
HOLDING_MONTHS_LAB = 1  # curso DHI original — só comparação / --holding-months 1

TOP_N = 10
RETURN_CAP = 0.75

START_DATE = "2005-01-01"
END_DATE = "2026-06-30"

BENCHMARK = "SPY"
EXCHANGE = "NYSE"

INITIAL_CAPITAL = 100_000.0
COMMISSION_PER_TRADE = 1.0  # broker barato US; use --commission 0 para baseline
SLIPPAGE_BPS = 10.0
RANDOM_SEED = 42

PKL_DAILY = DATA_DIR / "df_prices_daily.pkl"
PKL_MONTHLY = DATA_DIR / "df_prices_monthly.pkl"
PKL_TOP_ETFS = DATA_DIR / "top_etfs_monthly.pkl"
TRADES_LOG = DATA_DIR / "trades_log.txt"

DECILE_LOOKBACKS = (1, 3, 6, 9, 12)

# Live MT5: teto de margem do rebalance = % do EQUITY total (ex.: 30% de $10k = $3k).
MAX_MARGIN_USAGE_PERCENT = 30.0

# Stop de emergência por posição (queda % vs preço de abertura, antes do rebalance).
USE_EMERGENCY_STOP = True
MAX_DRAWDOWN_PER_POSITION_PERCENT = 12.0

# SL inicial no broker: 3×ATR(14) diário abaixo da entrada (rebalance).
USE_ATR_STOP = True
ATR_PERIOD = 14
ATR_SL_MULT = 3.0
