"""Walk-forward Heiken Ashi Trend D1.

  ./run.sh ha_trend_bot/backtest_oos.py us30-full
  ./run.sh ha_trend_bot/backtest_oos.py us30-is2025
  ./run.sh ha_trend_bot/backtest_oos.py us30-oos2026
  ./run.sh ha_trend_bot/backtest_oos.py gold-full
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import logging
import os

import MetaTrader5 as mt5

from ha_trend_bot import config
from ha_trend_bot.engine import HATrendEngine
from ha_trend_bot.profiles import apply, load
from mt5_connect import connect_mt5

_PROFILE_BY_SYMBOL = {
    "US30Cash": "us30_d1_exploratory",
    "GOLD": "gold_d1_exploratory",
}

_PERIODS = {
    "us30-full": ("US30Cash", "HA Trend D1 US30Cash", "01.01.2020", "01.06.2026 00:00"),
    "us30-is2025": ("US30Cash", "HA Trend D1 IS 2025 US30Cash", "01.01.2025", "31.12.2025 23:59"),
    "us30-oos2026": ("US30Cash", "HA Trend D1 OOS 2026 US30Cash", "01.01.2026", "01.06.2026 00:00"),
    "gold-full": ("GOLD", "HA Trend D1 GOLD", "01.01.2020", "01.06.2026 00:00"),
    "gold-is2025": ("GOLD", "HA Trend D1 IS 2025 GOLD", "01.01.2025", "31.12.2025 23:59"),
    "gold-oos2026": ("GOLD", "HA Trend D1 OOS 2026 GOLD", "01.01.2026", "01.06.2026 00:00"),
}


def main() -> None:
    from strategytester5.tester import StrategyTester

    key = (sys.argv[1] if len(sys.argv) > 1 else os.getenv("HA_WF", "us30-is2025")).lower()
    if key not in _PERIODS:
        raise SystemExit(f"Periodo invalido. Use: {', '.join(_PERIODS)}")

    symbol, bot_name, start, end = _PERIODS[key]
    profile_name = _PROFILE_BY_SYMBOL[symbol]
    profile = load(profile_name)
    apply(profile)

    tester_config = {
        "bot_name": bot_name,
        "symbols": [symbol],
        "timeframe": "Daily",
        "start_date": start,
        "end_date": end,
        **{k: v for k, v in config.BACKTEST_RANGE.items() if k not in ("start_date", "end_date")},
    }

    connect_mt5()
    tester = StrategyTester(
        tester_config=tester_config,
        mt5_instance=mt5,
        logging_level=logging.INFO,
    )
    engine = HATrendEngine(tester.simulated_mt5, symbols=[symbol], profile=profile)
    print(
        f"HA Trend WF | {key} | {symbol} | SL={config.PERCENT_SL}% TP={config.PERCENT_TP}% | "
        f"{start} -> {end}\n"
    )
    tester.run(engine.tick)

    from portfolio.validate_runner import validate_tester

    validate_tester(tester, f"ha_trend_{symbol.lower()}_{key}")

    mt5.shutdown()


if __name__ == "__main__":
    main()
