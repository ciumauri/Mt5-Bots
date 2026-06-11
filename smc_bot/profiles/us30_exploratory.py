"""US30Cash SMC Sniper M15 — exploracao (nao locked).

Foco NY killzone (Judas swing / sweep sessao + displacement pos-abertura).
MIN_FVG_PIPS converte via POINT (12p * 10 * 1.0 = gap minimo ~120 pts indice).
Ajustar apos baseline IS 2025 + grid search dedicado.
"""

from smc_bot.profiles import core

LOCKED = False
STATUS = "exploracao"

SYMBOL = "US30Cash"
SYMBOLS = [SYMBOL]
POINT = 1.0
SPREAD_PADDING = 3

MAGIC_NUMBER = 90008
BOT_VERSION = "SMC Sniper v1.0 US30Cash M15 [exploratory]"

TIMEFRAME = core.TIMEFRAME
TIMEFRAME_CTX = core.TIMEFRAME_CTX

USE_DYNAMIC_LOT = core.USE_DYNAMIC_LOT
RISK_PERCENT = core.RISK_PERCENT
RISK_BASE_BALANCE = core.RISK_BASE_BALANCE
MIN_LOT = core.MIN_LOT
MAX_LOT = core.MAX_LOT
MAX_TOTAL_POSITIONS = core.MAX_TOTAL_POSITIONS
MAX_TRADES_PER_DAY = core.MAX_TRADES_PER_DAY
SLIPPAGE = core.SLIPPAGE
POLL_SECONDS = core.POLL_SECONDS

USAR_ALVO_ESTRUTURAL = False
TARGET_RR = 2.5

MIN_BODY_RATIO = 0.60
MIN_BODY_POINTS = 0.0
MIN_FVG_PIPS = 12.0
REQUIRE_DISPLACEMENT = core.REQUIRE_DISPLACEMENT
SIMULATE_HL_EXITS = core.SIMULATE_HL_EXITS

ACEITA_LONDON = False
ACEITA_NY = True

BACKTEST_RANGE = core.BACKTEST_RANGE

# Eixos grid IS 2025 — escala indice (POINT=1.0, FVG em pts ~60-120)
GRID_AXES = {
    "body": (0.55, 0.60, 0.65),
    "fvg": (6.0, 9.0, 12.0),
    "rr": (2.0, 2.5, 3.0),
}
GRID_BASELINE_NET = 7.60
GRID_MIN_TRADES = 10
GRID_MIN_WR = 34.0
GRID_SLUG = "us30"
