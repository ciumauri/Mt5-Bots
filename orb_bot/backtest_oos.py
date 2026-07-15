"""Walk-forward ORB M15 — US30Cash baseline.

  ./run.sh orb_bot/backtest_oos.py is2025
  ./run.sh orb_bot/backtest_oos.py oos2026
  ./run.sh orb_bot/backtest_oos.py full
"""

import os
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
from orb_bot.profiles import core

SYMBOL = "US30Cash"

_PERIODS = {
    "is2025": (
        "ORB M15 US30Cash [baseline IS2025]",
        "01.01.2025",
        "31.12.2025 23:59",
    ),
    "oos2026": (
        "ORB M15 US30Cash [baseline OOS2026]",
        "01.01.2026",
        "01.06.2026 00:00",
    ),
    "fwd_junjul": (
        "ORB M15 US30Cash [fwd Jun-Jul 2026]",
        "01.06.2026",
        "15.07.2026 00:00",
    ),
    "full": (
        "ORB M15 US30Cash [baseline FULL]",
        "01.01.2025",
        "15.07.2026 00:00",
    ),
}


def main() -> None:
    from strategytester5.tester import StrategyTester

    profile_name = "us30_baseline"
    for i, a in enumerate(sys.argv[1:], start=1):
        if a.startswith("--profile="):
            profile_name = a.split("=", 1)[1]
        elif a == "--profile" and i + 1 < len(sys.argv):
            profile_name = sys.argv[i + 1]

    key = os.getenv("ORB_WF", "oos2026").lower()
    for a in sys.argv[1:]:
        al = a.lower()
        if al in _PERIODS:
            key = al
            break
    if key not in _PERIODS:
        raise SystemExit(f"Periodo invalido. Use: {', '.join(_PERIODS)}")

    apply(load(profile_name))
    bot_name, start, end = _PERIODS[key]
    bot_name = bot_name.replace("baseline", profile_name)

    tester_config = {
        "bot_name": bot_name,
        "symbols": [SYMBOL],
        "timeframe": "M15",
        "start_date": start,
        "end_date": end,
        "modelling": core.BACKTEST_RANGE["modelling"],
        "leverage": core.BACKTEST_RANGE["leverage"],
        "deposit": core.BACKTEST_RANGE["deposit"],
    }

    connect_mt5()
    tester = StrategyTester(
        tester_config=tester_config,
        mt5_instance=mt5,
        logging_level=logging.INFO,
    )
    engine = ORBEngine(tester.simulated_mt5, symbols=[SYMBOL])

    print(
        f"ORB {profile_name} | {key} | R={config.RANGE_MINUTES}m {config.ENTRY_TYPE} "
        f"RR={config.PAYOFF_RR} vol={config.USE_VOLUME_FILTER} "
        f"trend={getattr(config, 'USE_MACRO_TREND_FILTER', False)} | {start} -> {end}\n"
    )
    stats = tester.run(engine.tick)
    wr = stats.profit_trades / stats.total_trades * 100 if stats.total_trades else 0.0
    print(
        f"\nResultado: net={stats.net_profit:+.2f} trades={stats.total_trades} "
        f"WR={wr:.1f}% DD={stats.balance_drawdown_relative:.2f}%"
    )

    from portfolio.validate_runner import validate_tester

    validate_tester(tester, f"orb_us30_{profile_name}_{key}")

    mt5.shutdown()


if __name__ == "__main__":
    main()
