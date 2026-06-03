"""Produção — roda o Super Bot em conta real/demo."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import time

import MetaTrader5 as mt5

from mt5_connect import connect_mt5
from super_bot import config
from super_bot.engine import SuperBotEngine


def main() -> None:
    connect_mt5()
    engine = SuperBotEngine(mt5)

    print(f"Super Bot LIVE | magic={config.MAGIC_NUMBER} | symbols={config.SYMBOLS}")
    print("Ctrl+C para parar.\n")

    try:
        while True:
            engine.tick()
            time.sleep(config.POLL_SECONDS)
    except KeyboardInterrupt:
        print("\nEncerrando...")
    finally:
        mt5.shutdown()


if __name__ == "__main__":
    main()
