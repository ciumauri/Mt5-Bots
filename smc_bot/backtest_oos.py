"""Walk-forward SMC Sniper M15 — EURUSD locked.

  ./run.sh smc_bot/backtest_oos.py is2025
  ./run.sh smc_bot/backtest_oos.py oos2026
  ./run.sh smc_bot/backtest_oos.py
"""

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import logging

import MetaTrader5 as mt5

from mt5_connect import connect_mt5
from smc_bot import config
from smc_bot.engine import SMCEngine
from smc_bot.profiles import apply, load
from smc_bot.profiles import core

_PERIODS = {
    "is2025": (
        "SMC Sniper M15 EURUSD [LOCKED IS2025]",
        "01.01.2025",
        "31.12.2025 23:59",
    ),
    "oos2026": (
        "SMC Sniper M15 EURUSD [LOCKED OOS2026]",
        "01.01.2026",
        "05.06.2026 23:59",
    ),
}


def _avg_rr(stats) -> float:
    if stats.loss_trades <= 0 or stats.gross_loss == 0:
        return 0.0
    avg_win = stats.gross_profit / max(stats.profit_trades, 1)
    avg_loss = abs(stats.gross_loss) / stats.loss_trades
    return avg_win / avg_loss if avg_loss > 0 else 0.0


def main() -> None:
    from strategytester5.tester import StrategyTester

    key = (sys.argv[1] if len(sys.argv) > 1 else os.getenv("SMC_WF", "oos2026")).lower()
    if key not in _PERIODS:
        raise SystemExit(f"Periodo invalido. Use: {', '.join(_PERIODS)}")

    apply(load("eurusd_locked"))
    bot_name, start, end = _PERIODS[key]

    tester_config = {
        "bot_name": bot_name,
        "symbols": [config.SYMBOL],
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
        logging_level=logging.WARNING,
    )
    engine = SMCEngine(tester.simulated_mt5, symbols=[config.SYMBOL])

    london = "ON" if config.ACEITA_LONDON else "OFF"
    ny = "ON" if config.ACEITA_NY else "OFF"
    print(
        f"SMC Sniper LOCKED | {key} | Londres={london} NY={ny} | "
        f"TP=RR{config.TARGET_RR} | body>={config.MIN_BODY_RATIO} "
        f"min_fvg={config.MIN_FVG_PIPS}p | HL-sim M15 | {start} -> {end}\n"
    )

    t0 = time.perf_counter()
    stats = tester.run(engine.tick)
    elapsed = time.perf_counter() - t0

    if stats is None:
        print("\nERRO: StrategyTester retornou None (verifique historico M15 no MT5).")
        mt5.shutdown()
        raise SystemExit(1)

    wr = (100.0 * stats.profit_trades / stats.total_trades) if stats.total_trades else 0.0
    rr = _avg_rr(stats)
    print(
        f"\nResultado: net={stats.net_profit:+.2f} trades={stats.total_trades} "
        f"WR={wr:.1f}% DD={stats.balance_drawdown_relative:.2f}% "
        f"RR_medio={rr:.2f} tempo={elapsed:.1f}s"
    )
    mt5.shutdown()


if __name__ == "__main__":
    main()
