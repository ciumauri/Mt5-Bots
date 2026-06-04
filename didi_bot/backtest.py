"""Backtest — Agulhada do Didi."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import logging

import MetaTrader5 as mt5

from didi_bot import config
from didi_bot.engine import DidiBotEngine
from mt5_connect import connect_mt5


def main() -> None:
    from strategytester5.tester import StrategyTester

    connect_mt5()

    tester = StrategyTester(
        tester_config=config.BACKTEST,
        mt5_instance=mt5,
        logging_level=logging.INFO,
    )

    engine = DidiBotEngine(tester.simulated_mt5, symbols=config.BACKTEST["symbols"])
    print(f"Didi Agulhada BACKTEST | {config.BACKTEST['start_date']} -> {config.BACKTEST['end_date']}\n")

    tester.run(engine.tick)
    mt5.shutdown()


if __name__ == "__main__":
    main()
