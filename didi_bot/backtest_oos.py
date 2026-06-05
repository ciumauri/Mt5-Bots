"""Walk-forward / stress backtest — v1.4 Strict (só altera par/datas).

Uso:
  ./run.sh didi_bot/backtest_oos.py is2025
  ./run.sh didi_bot/backtest_oos.py oos2026
  ./run.sh didi_bot/backtest_oos.py gbpusd-full
  ./run.sh didi_bot/backtest_oos.py audusd-full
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
from mt5_connect import connect_mt5

_FULL_RANGE = {
    "start_date": "01.01.2025",
    "end_date": "01.06.2026 00:00",
}

WALK_FORWARD = {
    "is2025": {
        **config.BACKTEST,
        "bot_name": "Didi Agulhada v1.4 IS 2025 EURUSD",
        "start_date": "01.01.2025",
        "end_date": "31.12.2025 23:59",
    },
    "oos2026": {
        **config.BACKTEST,
        "bot_name": "Didi Agulhada v1.4 OOS 2026 EURUSD",
        "start_date": "01.01.2026",
        "end_date": "01.06.2026 00:00",
    },
    "gbpusd-full": {
        **config.BACKTEST,
        "bot_name": "Didi Agulhada v1.4 Strict GBPUSD",
        "symbols": ["GBPUSD"],
        **_FULL_RANGE,
    },
    "audusd-full": {
        **config.BACKTEST,
        "bot_name": "Didi Agulhada v1.4 Strict AUDUSD",
        "symbols": ["AUDUSD"],
        **_FULL_RANGE,
    },
}

_LABELS = {
    "is2025": "In-Sample (treino) EURUSD",
    "oos2026": "Out-of-Sample (validação cega) EURUSD",
    "gbpusd-full": "Stress test GBPUSD (2025 + jan–jun/2026)",
    "audusd-full": "Stress test AUDUSD (2025 + jan–jun/2026)",
}

def _resolve_period() -> tuple[str, dict]:
    key = (sys.argv[1] if len(sys.argv) > 1 else os.getenv("DIDI_WF_PERIOD", "is2025")).lower()
    if key not in WALK_FORWARD:
        valid = ", ".join(WALK_FORWARD)
        raise SystemExit(f"Período inválido: {key!r}. Use: {valid}")
    return key, WALK_FORWARD[key]


def main() -> None:
    from strategytester5.tester import StrategyTester

    period_key, tester_config = _resolve_period()
    connect_mt5()

    tester = StrategyTester(
        tester_config=tester_config,
        mt5_instance=mt5,
        logging_level=logging.INFO,
    )

    engine = DidiBotEngine(tester.simulated_mt5, symbols=tester_config["symbols"])
    label = _LABELS.get(period_key, period_key)
    symbols = ", ".join(tester_config["symbols"])
    print(
        f"Didi v1.4 — {label} | {symbols} | "
        f"{tester_config['start_date']} -> {tester_config['end_date']}\n"
    )
    tester.run(engine.tick)
    mt5.shutdown()


if __name__ == "__main__":
    main()
