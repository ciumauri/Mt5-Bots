"""Walk-forward / stress backtest — v1.4 Strict.

Uso:
  ./run.sh didi_bot/backtest_oos.py is2025          # EURUSD locked
  ./run.sh didi_bot/backtest_oos.py oos2026         # EURUSD locked
  ./run.sh didi_bot/backtest_oos.py gbpusd-full
  ./run.sh didi_bot/backtest_oos.py audusd-full
  ./run.sh didi_bot/backtest_oos.py audusd-is2025
  ./run.sh didi_bot/backtest_oos.py audusd-oos2026
  ./run.sh didi_bot/backtest_oos.py usdjpy-full
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import logging
import os

import MetaTrader5 as mt5

from didi_bot import config
from didi_bot.engine import DidiBotEngine
from didi_bot.profiles import apply, load
from didi_bot.profiles import v14_strict_core as core
from mt5_connect import connect_mt5

_DEPOSIT = core.BACKTEST_RANGE["deposit"]
_MODELLING = core.BACKTEST_RANGE["modelling"]
_LEVERAGE = core.BACKTEST_RANGE["leverage"]
_FULL_START = core.BACKTEST_RANGE["start_date"]
_FULL_END = core.BACKTEST_RANGE["end_date"]


def _tester_cfg(symbol: str, bot_name: str, start: str, end: str) -> dict:
    return {
        "bot_name": bot_name,
        "symbols": [symbol],
        "timeframe": "H1",
        "start_date": start,
        "end_date": end,
        "modelling": _MODELLING,
        "leverage": _LEVERAGE,
        "deposit": _DEPOSIT,
    }


WALK_FORWARD = {
    "is2025": _tester_cfg(
        "EURUSD",
        "Didi Agulhada v1.4 IS 2025 EURUSD [LOCKED]",
        "01.01.2025",
        "31.12.2025 23:59",
    ),
    "oos2026": _tester_cfg(
        "EURUSD",
        "Didi Agulhada v1.4 OOS 2026 EURUSD [LOCKED]",
        "01.01.2026",
        _FULL_END,
    ),
    "gbpusd-full": _tester_cfg("GBPUSD", "Didi Agulhada v1.4 Strict GBPUSD", _FULL_START, _FULL_END),
    "audusd-full": _tester_cfg("AUDUSD", "Didi Agulhada v1.4 Strict AUDUSD", _FULL_START, _FULL_END),
    "audusd-is2025": _tester_cfg(
        "AUDUSD",
        "Didi Agulhada v1.4 IS 2025 AUDUSD",
        "01.01.2025",
        "31.12.2025 23:59",
    ),
    "audusd-oos2026": _tester_cfg(
        "AUDUSD",
        "Didi Agulhada v1.4 OOS 2026 AUDUSD",
        "01.01.2026",
        _FULL_END,
    ),
    "usdjpy-full": _tester_cfg("USDJPY", "Didi Agulhada v1.4 Strict USDJPY", _FULL_START, _FULL_END),
    "usdcad-full": _tester_cfg("USDCAD", "Didi Agulhada v1.4 Strict USDCAD", _FULL_START, _FULL_END),
    "nzdusd-full": _tester_cfg("NZDUSD", "Didi Agulhada v1.4 Strict NZDUSD", _FULL_START, _FULL_END),
}

_LABELS = {
    "is2025": "In-Sample (treino) EURUSD [LOCKED]",
    "oos2026": "Out-of-Sample EURUSD [LOCKED]",
    "gbpusd-full": "Stress test GBPUSD (mesmos params v1.4)",
    "audusd-full": "Stress test AUDUSD full (mesmos params v1.4)",
    "audusd-is2025": "In-Sample 2025 AUDUSD",
    "audusd-oos2026": "Out-of-Sample 2026 AUDUSD",
    "usdjpy-full": "Stress test USDJPY (mesmos params v1.4)",
    "usdcad-full": "Stress test USDCAD (mesmos params v1.4)",
    "nzdusd-full": "Stress test NZDUSD (mesmos params v1.4)",
}


def _resolve_period() -> tuple[str, dict]:
    key = (sys.argv[1] if len(sys.argv) > 1 else os.getenv("DIDI_WF_PERIOD", "gbpusd-full")).lower()
    if key not in WALK_FORWARD:
        valid = ", ".join(WALK_FORWARD)
        raise SystemExit(f"Periodo invalido: {key!r}. Use: {valid}")
    return key, WALK_FORWARD[key]


def _apply_for_symbol(symbol: str, tester_config: dict) -> None:
    locked_map = {"EURUSD": "eurusd_v14_strict", "AUDUSD": "audusd_v14_strict"}
    if symbol in locked_map:
        apply(load(locked_map[symbol]))
    else:
        apply(load("v14_strict_explore"))
        config.SYMBOLS = [symbol]
        config.BOT_VERSION = f"v1.4 Strict H1 {symbol} [explore]"
    config.BACKTEST = tester_config


def main() -> None:
    from strategytester5.tester import StrategyTester

    period_key, tester_config = _resolve_period()
    symbol = tester_config["symbols"][0]
    _apply_for_symbol(symbol, tester_config)

    connect_mt5()

    tester = StrategyTester(
        tester_config=tester_config,
        mt5_instance=mt5,
        logging_level=logging.INFO,
    )

    engine = DidiBotEngine(tester.simulated_mt5, symbols=tester_config["symbols"])
    label = _LABELS.get(period_key, period_key)
    print(
        f"Didi v1.4 — {label} | {symbol} | "
        f"{tester_config['start_date']} -> {tester_config['end_date']}\n"
    )
    tester.run(engine.tick)

    from portfolio.validate_runner import validate_tester

    period_key = (sys.argv[1] if len(sys.argv) > 1 else os.getenv("DIDI_WF_PERIOD", "gbpusd-full")).lower()
    validate_tester(tester, f"didi_{symbol.lower()}_{period_key}")

    mt5.shutdown()


if __name__ == "__main__":
    main()
