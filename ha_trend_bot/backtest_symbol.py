"""Backtest Heiken Ashi Trend D1.

  ./run.sh ha_trend_bot/backtest_symbol.py US30Cash
  ./run.sh ha_trend_bot/backtest_symbol.py GOLD --profile gold_d1_exploratory
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import logging

import MetaTrader5 as mt5

from ha_trend_bot import config
from ha_trend_bot.engine import HATrendEngine
from ha_trend_bot.profiles import apply, load
from mt5_connect import connect_mt5


def _resolve_symbol(raw: str) -> str:
    key = raw.upper().replace(" ", "")
    if key in ("US30", "US30CASH"):
        return "US30Cash"
    if key == "GOLD":
        return "GOLD"
    return raw


def main() -> None:
    from strategytester5.tester import StrategyTester

    args = [a for a in sys.argv[1:] if a]
    if not args:
        raise SystemExit(
            "Uso: ./run.sh ha_trend_bot/backtest_symbol.py SYMBOL [--profile NAME]"
        )

    profile_name = "us30_d1_exploratory"
    symbol = None
    i = 0
    while i < len(args):
        if args[i] == "--profile" and i + 1 < len(args):
            profile_name = args[i + 1]
            i += 2
            continue
        if not args[i].startswith("-"):
            symbol = _resolve_symbol(args[i])
        i += 1

    profile = load(profile_name)
    apply(profile)
    symbol = symbol or profile.SYMBOL

    tester_config = {
        "bot_name": getattr(profile, "BOT_VERSION", f"HA Trend D1 {symbol}"),
        "symbols": [symbol],
        **config.BACKTEST_RANGE,
    }

    connect_mt5()

    tester = StrategyTester(
        tester_config=tester_config,
        mt5_instance=mt5,
        logging_level=logging.INFO,
    )

    engine = HATrendEngine(tester.simulated_mt5, symbols=[symbol], profile=profile)
    print(
        f"{profile.BOT_VERSION} | magic={profile.MAGIC_NUMBER} | "
        f"SL={config.PERCENT_SL}% TP={config.PERCENT_TP}% | "
        f"{tester_config['start_date']} -> {tester_config['end_date']}\n"
    )
    tester.run(engine.tick)
    mt5.shutdown()


if __name__ == "__main__":
    main()
