"""Compara v1.4 Strict (EURUSD) em vários timeframes — parâmetros iguais.

Uso:
  ./run.sh didi_bot/backtest_timeframe.py          # M5, M15, M30
  ./run.sh didi_bot/backtest_timeframe.py m15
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
from mt5_connect import connect_mt5

_FULL = {
    "start_date": "01.01.2025",
    "end_date": "01.06.2026 00:00",
}

TIMEFRAMES = {
    "m5": (mt5.TIMEFRAME_M5, "M5"),
    "m15": (mt5.TIMEFRAME_M15, "M15"),
    "m30": (mt5.TIMEFRAME_M30, "M30"),
    "h1": (mt5.TIMEFRAME_H1, "H1"),
}


def run_one(key: str) -> dict:
    from strategytester5.tester import StrategyTester

    tf_const, tf_label = TIMEFRAMES[key]
    orig_tf = config.TIMEFRAME
    config.TIMEFRAME = tf_const

    tester_config = {
        **config.BACKTEST,
        "bot_name": f"Didi Agulhada v1.4 Strict EURUSD {tf_label}",
        "timeframe": tf_label,
        **_FULL,
    }

    print(f"\n=== {tf_label} | {tester_config['start_date']} -> {tester_config['end_date']} ===\n")

    try:
        tester = StrategyTester(
            tester_config=tester_config,
            mt5_instance=mt5,
            logging_level=logging.CRITICAL,
        )
        engine = DidiBotEngine(tester.simulated_mt5, symbols=["EURUSD"])
        stats = tester.run(engine.tick)
        wr = stats.profit_trades / stats.total_trades * 100 if stats.total_trades else 0
        return {
            "tf": tf_label,
            "net": round(stats.net_profit, 2),
            "trades": stats.total_trades,
            "wr": round(wr, 1),
            "payoff": round(stats.expected_payoff, 2),
            "dd": round(stats.balance_drawdown_maximal, 2),
        }
    finally:
        config.TIMEFRAME = orig_tf


def main() -> None:
    keys = [sys.argv[1].lower()] if len(sys.argv) > 1 else ["m5", "m15", "m30"]
    for k in keys:
        if k not in TIMEFRAMES:
            raise SystemExit(f"Timeframe inválido: {k}. Use: {', '.join(TIMEFRAMES)}")

    connect_mt5()
    rows = []
    for k in keys:
        rows.append(run_one(k))

    print("\n--- Resumo EURUSD v1.4 (mesmos parâmetros) ---")
    print(f"{'TF':<6} {'Lucro':>8} {'Trades':>7} {'WR%':>6} {'Payoff':>8} {'DD$':>6}")
    print("-" * 48)
    for r in rows:
        print(
            f"{r['tf']:<6} {r['net']:>+8.2f} {r['trades']:>7} "
            f"{r['wr']:>5.1f}% {r['payoff']:>+8.2f} {r['dd']:>6.2f}"
        )
    print(f"{'H1*':<6} {9.14:>+8.2f} {14:>7} {57.1:>5.1f}% {0.65:>+8.2f} {4.23:>6.2f}  (referência)")
    mt5.shutdown()


if __name__ == "__main__":
    main()
