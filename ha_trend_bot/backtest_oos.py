"""Walk-forward Heiken Ashi Trend.

  ./run.sh ha_trend_bot/backtest_oos.py us30-h4-is2025
  ./run.sh ha_trend_bot/backtest_oos.py gold-h4-full
  ./run.sh ha_trend_bot/backtest_oos.py us30-is2025 --profile us30_d1_exploratory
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

_PERIODS = {
    # H4 + EMA200 (lab atual)
    "us30-h4-full": ("US30Cash", "us30_h4_ema200", "HA Trend H4 US30Cash", "01.01.2020", "01.06.2026 00:00"),
    "us30-h4-is2025": ("US30Cash", "us30_h4_ema200", "HA Trend H4 IS 2025 US30Cash", "01.01.2025", "31.12.2025 23:59"),
    "us30-h4-oos2026": ("US30Cash", "us30_h4_ema200", "HA Trend H4 OOS 2026 US30Cash", "01.01.2026", "01.06.2026 00:00"),
    "gold-h4-full": ("GOLD", "gold_h4_ema200", "HA Trend H4 GOLD", "01.01.2020", "01.06.2026 00:00"),
    "gold-h4-is2025": ("GOLD", "gold_h4_ema200", "HA Trend H4 IS 2025 GOLD", "01.01.2025", "31.12.2025 23:59"),
    "gold-h4-oos2026": ("GOLD", "gold_h4_ema200", "HA Trend H4 OOS 2026 GOLD", "01.01.2026", "01.06.2026 00:00"),
    # D1 legado
    "us30-full": ("US30Cash", "us30_d1_exploratory", "HA Trend D1 US30Cash", "01.01.2020", "01.06.2026 00:00"),
    "us30-is2025": ("US30Cash", "us30_d1_exploratory", "HA Trend D1 IS 2025 US30Cash", "01.01.2025", "31.12.2025 23:59"),
    "us30-oos2026": ("US30Cash", "us30_d1_exploratory", "HA Trend D1 OOS 2026 US30Cash", "01.01.2026", "01.06.2026 00:00"),
    "gold-full": ("GOLD", "gold_d1_exploratory", "HA Trend D1 GOLD", "01.01.2020", "01.06.2026 00:00"),
    "gold-is2025": ("GOLD", "gold_d1_exploratory", "HA Trend D1 IS 2025 GOLD", "01.01.2025", "31.12.2025 23:59"),
    "gold-oos2026": ("GOLD", "gold_d1_exploratory", "HA Trend D1 OOS 2026 GOLD", "01.01.2026", "01.06.2026 00:00"),
}


def _parse_argv() -> tuple[str, str | None]:
    args = [a for a in sys.argv[1:] if a]
    key = os.getenv("HA_WF", "us30-h4-is2025").lower()
    profile_override = None
    i = 0
    while i < len(args):
        if args[i] == "--profile" and i + 1 < len(args):
            profile_override = args[i + 1]
            i += 2
            continue
        if not args[i].startswith("-"):
            key = args[i].lower()
        i += 1
    return key, profile_override


def main() -> None:
    from strategytester5.tester import StrategyTester

    key, profile_override = _parse_argv()
    if key not in _PERIODS:
        raise SystemExit(f"Periodo invalido. Use: {', '.join(_PERIODS)}")

    symbol, profile_name, bot_name, start, end = _PERIODS[key]
    if profile_override:
        profile_name = profile_override

    profile = load(profile_name)
    apply(profile)
    tf = config.BACKTEST_RANGE.get("timeframe", "Daily")

    tester_config = {
        "bot_name": bot_name,
        "symbols": [symbol],
        "timeframe": tf,
        "start_date": start,
        "end_date": end,
        **{k: v for k, v in config.BACKTEST_RANGE.items() if k not in ("start_date", "end_date", "timeframe")},
    }

    connect_mt5()
    tester = StrategyTester(
        tester_config=tester_config,
        mt5_instance=mt5,
        logging_level=logging.INFO,
    )
    engine = HATrendEngine(tester.simulated_mt5, symbols=[symbol], profile=profile)
    ema_tag = f" EMA{config.MACRO_TREND_EMA_SPAN}" if config.USE_MACRO_TREND_FILTER else ""
    print(
        f"HA Trend WF | {key} | {symbol} | {tf}{ema_tag} | "
        f"SL={config.PERCENT_SL}% TP={config.PERCENT_TP}% | {start} -> {end}\n"
    )
    tester.run(engine.tick)

    from portfolio.validate_runner import validate_tester

    slug = f"ha_trend_{symbol.lower()}_{key.replace('-', '_')}"
    validate_tester(tester, slug)

    mt5.shutdown()


if __name__ == "__main__":
    main()
