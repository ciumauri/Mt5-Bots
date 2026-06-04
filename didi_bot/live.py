"""Produção — Agulhada do Didi."""

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import MetaTrader5 as mt5

from didi_bot import config
from didi_bot.engine import DidiBotEngine
from mt5_connect import connect_mt5


def main() -> None:
    connect_mt5()
    engine = DidiBotEngine(mt5)

    print(f"Didi Agulhada LIVE | magic={config.MAGIC_NUMBER} | symbols={config.SYMBOLS}")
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
