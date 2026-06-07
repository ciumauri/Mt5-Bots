"""Backtest Super Bot MR v1.2 em qualquer par.

Uso:
  ./run.sh super_bot/backtest_symbol.py USDCAD
  ./run.sh super_bot/backtest_symbol.py GBPUSD
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import logging

import MetaTrader5 as mt5

from mt5_connect import connect_mt5
from super_bot import config
from super_bot.engine import SuperBotEngine

_REJECTED_BY_DIDI = ("GBPUSD", "USDCAD", "USDJPY", "NZDUSD", "USDCHF")


def _parse_symbol() -> str:
    if len(sys.argv) < 2:
        raise SystemExit(
            "Informe o simbolo.\n"
            f"  Sugeridos (Didi rejeitou): {', '.join(_REJECTED_BY_DIDI)}\n"
            "  Ex.: ./run.sh super_bot/backtest_symbol.py USDCAD"
        )
    return sys.argv[1].upper()


def main() -> None:
    from strategytester5.tester import StrategyTester

    symbol = _parse_symbol()
    tester_config = {
        **config.BACKTEST,
        "bot_name": f"Super Bot v1.2 MR {symbol}",
        "symbols": [symbol],
        "deposit": 10000,
    }
    config.BACKTEST = tester_config
    config.RISK_PERCENT = 1.0
    config.RISK_BASE_BALANCE = 10000.0

    connect_mt5()

    tester = StrategyTester(
        tester_config=tester_config,
        mt5_instance=mt5,
        logging_level=logging.INFO,
    )

    engine = SuperBotEngine(tester.simulated_mt5, symbols=[symbol])
    print(
        f"Super Bot MR v1.2 | {symbol} | 1% risco $10k | "
        f"{tester_config['start_date']} -> {tester_config['end_date']}\n"
    )
    tester.run(engine.tick)
    mt5.shutdown()


if __name__ == "__main__":
    main()
