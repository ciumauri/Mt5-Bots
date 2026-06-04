import MetaTrader5 as mt5

# --- Conta / execução ---
MAGIC_NUMBER = 90001
SLIPPAGE = 100
POLL_SECONDS = 5

# --- Ativos (XM Global: ouro = GOLD, não XAUUSD) ---
# USDJPY removido temporariamente (P/L e sizing inconsistentes no simulador)
SYMBOLS = ["EURUSD", "GBPUSD", "AUDUSD", "GOLD"]

# --- Timeframes ---
TIMEFRAME_TREND = mt5.TIMEFRAME_H4
TIMEFRAME_ENTRY = mt5.TIMEFRAME_H1

# --- Estratégia (ajuste aqui durante desenvolvimento) ---
SMA_TREND_WINDOW = 200
BB_WINDOW = 20
BB_DEVIATION = 2
RR_RATIO = 2.0  # risco 1 : recompensa RR_RATIO (SL = delta/RR, TP = bb_mid)

# --- Filtros de entrada (v1.2) ---
REQUIRE_BAND_REENTRY = True  # exige fechamento de volta dentro da banda (confirmação MR)
MIN_TP_PIPS = 10  # recompensa mínima até bb_mid (evita trades micro)
MAX_TP_PIPS = 60  # ignora extensões extremas da banda
USE_RSI_FILTER = True
RSI_PERIOD = 14
RSI_LONG_MAX = 45  # long: RSI abaixo deste valor (pullback oversold)
RSI_SHORT_MIN = 55  # short: RSI acima deste valor (pullback overbought)
ALLOW_LONG = True
ALLOW_SHORT = True

# --- Risco ---
MAX_POSITIONS_PER_SYMBOL = 1
MAX_TOTAL_POSITIONS = 1
RISK_PERCENT = 0.0  # 0 = volume fixo; se > 0, usa RISK_BASE_BALANCE (sem compounding)
RISK_BASE_BALANCE = 1000.0  # base fixa para cálculo de risco (%), não equity
FIXED_VOLUME = 0.01
MAX_LOT_SIZE = 0.10  # teto de lote por trade

# --- Backtest ---
BACKTEST = {
    "bot_name": "Super Bot v1.2 EURUSD",
    "symbols": ["EURUSD"],
    "timeframe": "H1",
    "start_date": "01.01.2025",
    "end_date": "01.06.2026 00:00",
    "modelling": "Open price only",
    "leverage": "1:100",
    "deposit": 1000,
}
