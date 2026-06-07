"""Backtest ORB M15 — US30Cash.

  ./run.sh orb_bot/backtest_symbol.py
  ./run.sh orb_bot/backtest_symbol.py --locked
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import logging

import MetaTrader5 as mt5

from mt5_connect import connect_mt5
from orb_bot import config
from orb_bot.engine import ORBEngine
from orb_bot.profiles import apply, load


def main() -> None:
    from strategytester5.tester import StrategyTester

    args = [a for a in sys.argv[1:] if a and not a.startswith("-")]
    raw = args[0] if args else config.SYMBOL
    key = raw.upper().replace(" ", "")

    if key not in ("US30CASH", "US100CASH"):
        raise SystemExit("ORB baseline: US30Cash ou US100Cash")

    apply(load("us30_baseline"))
    symbol = "US30Cash" if key == "US30CASH" else "US100Cash"
    if key == "US100CASH":
        config.SYMBOL = symbol
        config.SYMBOLS = [symbol]

    locked = "--locked" in sys.argv
    if locked:
        apply(load("us30_locked"))
        symbol = "US30Cash"
        config.SYMBOL = symbol
        config.SYMBOLS = [symbol]

    tag = "LOCKED" if locked else "baseline"

    tester_config = {
        "bot_name": f"ORB M15 {symbol} [{tag} IS2025]",
        "symbols": [symbol],
        **config.BACKTEST_RANGE,
        "start_date": "01.01.2025",
        "end_date": "31.12.2025 23:59",
    }

    connect_mt5()

    tester = StrategyTester(
        tester_config=tester_config,
        mt5_instance=mt5,
        logging_level=logging.INFO,
    )

    engine = ORBEngine(tester.simulated_mt5, symbols=[symbol])
    print(
        f"ORB M15 {symbol} | range={config.RANGE_MINUTES}m entry={config.ENTRY_TYPE} "
        f"RR={config.PAYOFF_RR} vol={config.USE_VOLUME_FILTER} | "
        f"{tester_config['start_date']} -> {tester_config['end_date']}\n"
    )
    stats = tester.run(engine.tick)
    print(
        f"\nResultado: net={stats.net_profit:+.2f} trades={stats.total_trades} "
        f"WR={stats.profit_trades / stats.total_trades * 100 if stats.total_trades else 0:.1f}% "
        f"DD={stats.balance_drawdown_relative:.2f}%"
    )
    mt5.shutdown()


if __name__ == "__main__":
    main()
