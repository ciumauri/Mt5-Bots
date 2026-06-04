"""Grid search de parâmetros — EURUSD, período do BACKTEST em config."""

import csv
import itertools
import logging
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import MetaTrader5 as mt5

from mt5_connect import connect_mt5
from super_bot import config
from super_bot.engine import SuperBotEngine

RR_VALUES = [2.0, 2.5, 3.0]
MIN_TP_VALUES = [10, 15, 20]
ALLOW_LONG_VALUES = [True, False]
RESULTS_CSV = ROOT / "Reports" / "grid_search_eurusd.csv"


def _apply_params(rr: float, min_tp: int, allow_long: bool) -> None:
    config.RR_RATIO = rr
    config.MIN_TP_PIPS = min_tp
    config.ALLOW_LONG = allow_long
    config.ALLOW_SHORT = True


def _run_case(rr: float, min_tp: int, allow_long: bool):
    from strategytester5.tester import StrategyTester

    _apply_params(rr, min_tp, allow_long)
    label = f"RR{rr}_TP{min_tp}_L{int(allow_long)}"
    tester_config = {
        **config.BACKTEST,
        "bot_name": f"Grid {label}",
    }

    tester = StrategyTester(
        tester_config=tester_config,
        mt5_instance=mt5,
        logging_level=logging.CRITICAL,
    )
    engine = SuperBotEngine(tester.simulated_mt5, symbols=config.BACKTEST["symbols"])
    stats = tester.run(engine.tick)

    win_rate = (
        stats.profit_trades / stats.total_trades * 100
        if stats.total_trades > 0
        else 0.0
    )
    return {
        "rr_ratio": rr,
        "min_tp_pips": min_tp,
        "allow_long": allow_long,
        "net_profit": round(stats.net_profit, 2),
        "profit_factor": round(stats.profit_factor, 2),
        "total_trades": stats.total_trades,
        "win_rate_pct": round(win_rate, 2),
        "max_dd_pct": round(stats.balance_drawdown_maximal, 2),
        "expected_payoff": round(float(stats.expected_payoff), 2),
        "long_trades": stats.total_long_trades,
        "short_trades": stats.total_short_trades,
    }


def main() -> None:
    connect_mt5()
    combos = list(itertools.product(RR_VALUES, MIN_TP_VALUES, ALLOW_LONG_VALUES))
    total = len(combos)
    rows = []

    print(f"Grid search EURUSD | {total} combinacoes | {config.BACKTEST['start_date']} -> {config.BACKTEST['end_date']}\n")

    t0 = time.time()
    for i, (rr, min_tp, allow_long) in enumerate(combos, 1):
        print(f"[{i}/{total}] RR={rr} MIN_TP={min_tp} ALLOW_LONG={allow_long} ...", flush=True)
        row = _run_case(rr, min_tp, allow_long)
        rows.append(row)
        print(
            f"    -> net={row['net_profit']:+.2f} PF={row['profit_factor']:.2f} "
            f"trades={row['total_trades']} WR={row['win_rate_pct']:.1f}%",
            flush=True,
        )

    rows.sort(key=lambda r: (r["net_profit"], r["profit_factor"]), reverse=True)

    RESULTS_CSV.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    elapsed = time.time() - t0
    best = rows[0]
    positive = [r for r in rows if r["net_profit"] > 0]

    print(f"\nConcluido em {elapsed / 60:.1f} min. Resultados: {RESULTS_CSV}\n")
    print("Top 5:")
    for r in rows[:5]:
        print(
            f"  RR={r['rr_ratio']} MIN_TP={r['min_tp_pips']} LONG={r['allow_long']} | "
            f"net={r['net_profit']:+.2f} PF={r['profit_factor']:.2f} "
            f"WR={r['win_rate_pct']:.1f}% trades={r['total_trades']}"
        )

    if positive:
        print(f"\nConfiguracoes positivas: {len(positive)}")
        b = positive[0]
        print(
            f"MELHOR: RR={b['rr_ratio']} MIN_TP={b['min_tp_pips']} ALLOW_LONG={b['allow_long']} "
            f"-> net={b['net_profit']:+.2f}"
        )
    else:
        print("\nNenhuma configuracao positiva neste grid.")

    mt5.shutdown()


if __name__ == "__main__":
    main()
