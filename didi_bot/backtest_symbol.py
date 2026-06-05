"""Backtest v1.4 Strict em qualquer par (EURUSD locked ou exploracao).

Uso:
  ./run.sh didi_bot/backtest_symbol.py GBPUSD
  ./run.sh didi_bot/backtest_symbol.py AUDUSD
  ./run.sh didi_bot/backtest_symbol.py EURUSD --locked
  ./run.sh didi_bot/backtest_symbol.py USDJPY
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import logging

import MetaTrader5 as mt5

from didi_bot import config
from didi_bot.engine import DidiBotEngine
from didi_bot.profiles import apply, load
from mt5_connect import connect_mt5

_EXPLORATION_PAIRS = ("GBPUSD", "AUDUSD", "USDJPY", "USDCAD", "NZDUSD", "USDCHF")


_LOCKED_PROFILES = {
    "EURUSD": "eurusd_v14_strict",
    "AUDUSD": "audusd_v14_strict",
}


def _parse_args() -> tuple[str, bool]:
    args = [a for a in sys.argv[1:] if a]
    if not args:
        raise SystemExit(
            "Informe o simbolo.\n"
            f"  Ex.: ./run.sh didi_bot/backtest_symbol.py GBPUSD\n"
            f"  Pares sugeridos: {', '.join(_EXPLORATION_PAIRS)}\n"
            "  EURUSD validado: ./run.sh didi_bot/backtest_symbol.py EURUSD --locked"
        )

    locked = "--locked" in args
    symbol = next(a.upper() for a in args if not a.startswith("-"))
    return symbol, locked


def main() -> None:
    from strategytester5.tester import StrategyTester

    symbol, locked = _parse_args()

    if locked:
        profile = _LOCKED_PROFILES.get(symbol)
        if profile is None:
            valid = ", ".join(_LOCKED_PROFILES)
            raise SystemExit(f"--locked disponivel apenas para: {valid}")
        apply(load(profile))
    else:
        apply(load("v14_strict_explore"))
        config.SYMBOLS = [symbol]
        config.BOT_VERSION = f"v1.4 Strict H1 {symbol} [explore]"
        config.BACKTEST = {
            **config.BACKTEST,
            "bot_name": f"Didi Agulhada v1.4 Strict {symbol}",
            "symbols": [symbol],
        }

    connect_mt5()

    tester = StrategyTester(
        tester_config=config.BACKTEST,
        mt5_instance=mt5,
        logging_level=logging.INFO,
    )

    engine = DidiBotEngine(tester.simulated_mt5, symbols=config.SYMBOLS)
    status = "LOCKED" if locked else "explore"
    print(
        f"Didi v1.4 Strict | {symbol} [{status}] | "
        f"{config.BACKTEST['start_date']} -> {config.BACKTEST['end_date']}\n"
    )
    tester.run(engine.tick)
    mt5.shutdown()


if __name__ == "__main__":
    main()
