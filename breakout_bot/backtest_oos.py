"""Walk-forward Breakout H1.

  ./run.sh breakout_bot/backtest_oos.py gbpusd-full
  ./run.sh breakout_bot/backtest_oos.py gbpusd-is2025
  ./run.sh breakout_bot/backtest_oos.py gbpusd-oos2026
  ./run.sh breakout_bot/backtest_oos.py gold-full
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import logging
import os

import MetaTrader5 as mt5

from breakout_bot import config
from breakout_bot.engine import BreakoutEngine
from mt5_connect import connect_mt5

_PERIODS = {
    "gbpusd-full": ("GBPUSD", "Breakout H1 GBPUSD", "01.01.2025", "01.06.2026 00:00"),
    "gbpusd-is2025": ("GBPUSD", "Breakout H1 IS 2025 GBPUSD", "01.01.2025", "31.12.2025 23:59"),
    "gbpusd-oos2026": ("GBPUSD", "Breakout H1 OOS 2026 GBPUSD", "01.01.2026", "01.06.2026 00:00"),
    "gold-full": ("GOLD", "Breakout H1 GOLD [LOCKED]", "01.01.2025", "01.06.2026 00:00"),
    "gold-is2025": ("GOLD", "Breakout H1 IS 2025 GOLD [LOCKED]", "01.01.2025", "31.12.2025 23:59"),
    "gold-oos2026": ("GOLD", "Breakout H1 OOS 2026 GOLD [LOCKED]", "01.01.2026", "01.06.2026 00:00"),
}


def main() -> None:
    from strategytester5.tester import StrategyTester

    key = (sys.argv[1] if len(sys.argv) > 1 else os.getenv("BO_WF", "gbpusd-is2025")).lower()
    if key not in _PERIODS:
        raise SystemExit(f"Periodo invalido. Use: {', '.join(_PERIODS)}")

    symbol, bot_name, start, end = _PERIODS[key]
    if symbol == "GOLD":
        from breakout_bot.profiles import apply, load

        apply(load("gold_locked"))

    tester_config = {
        "bot_name": bot_name,
        "symbols": [symbol],
        "timeframe": "H1",
        "start_date": start,
        "end_date": end,
        **{k: v for k, v in config.BACKTEST_RANGE.items() if k not in ("start_date", "end_date")},
    }

    connect_mt5()
    tester = StrategyTester(tester_config=tester_config, mt5_instance=mt5, logging_level=logging.INFO)
    engine = BreakoutEngine(tester.simulated_mt5, symbols=[symbol])
    print(f"Breakout WF | {key} | {symbol} | {start} -> {end}\n")
    tester.run(engine.tick)

    from portfolio.validate_runner import validate_tester

    validate_tester(tester, f"breakout_{symbol.lower()}_{key}")

    mt5.shutdown()


if __name__ == "__main__":
    main()
