"""Backtest — valide a estratégia antes de ir para produção."""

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


def main() -> None:
    from strategytester5.tester import StrategyTester

    connect_mt5()

    tester = StrategyTester(
        tester_config=config.BACKTEST,
        mt5_instance=mt5,
        logging_level=logging.INFO,
    )

    engine = SuperBotEngine(tester.simulated_mt5, symbols=config.BACKTEST["symbols"])
    print(f"Super Bot BACKTEST | {config.BACKTEST['start_date']} -> {config.BACKTEST['end_date']}\n")

    tester.run(engine.tick)
    mt5.shutdown()


if __name__ == "__main__":
    main()
