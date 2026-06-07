"""Backtest Breakout H1 — GOLD locked.

  ./run.sh breakout_bot/backtest_symbol.py GOLD
  ./run.sh breakout_bot/backtest_symbol.py GOLD --locked
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import logging

import MetaTrader5 as mt5

from breakout_bot import config
from breakout_bot.engine import BreakoutEngine
from breakout_bot.profiles import apply, load
from mt5_connect import connect_mt5


def main() -> None:
    from strategytester5.tester import StrategyTester

    args = [a for a in sys.argv[1:] if a]
    if not args:
        raise SystemExit("Uso: ./run.sh breakout_bot/backtest_symbol.py GOLD [--locked]")

    symbol = next(a.upper() for a in args if not a.startswith("-"))
    if symbol != "GOLD":
        raise SystemExit("Breakout locked apenas para GOLD. Use: GOLD")

    apply(load("gold_locked"))

    tester_config = {
        "bot_name": f"Breakout H1 GOLD [LOCKED]",
        "symbols": [symbol],
        **config.BACKTEST_RANGE,
    }

    connect_mt5()

    tester = StrategyTester(
        tester_config=tester_config,
        mt5_instance=mt5,
        logging_level=logging.INFO,
    )

    engine = BreakoutEngine(tester.simulated_mt5, symbols=[symbol])
    print(
        f"Breakout H1 GOLD [LOCKED] | W={config.WINDOW} S={config.SHIFT} RR={config.RR_RATIO} | "
        f"1% risco $10k | {tester_config['start_date']} -> {tester_config['end_date']}\n"
    )
    tester.run(engine.tick)
    mt5.shutdown()


if __name__ == "__main__":
    main()
