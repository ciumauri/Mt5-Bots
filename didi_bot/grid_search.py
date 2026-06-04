"""Grid search — Didi Agulhada H1."""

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

from didi_bot import config
from didi_bot.engine import DidiBotEngine
from mt5_connect import connect_mt5

COMPRESSION_VALUES = [30, 40, 50]
RR_VALUES = [2.0, 2.5, 3.0]
ADX_MIN_VALUES = [0, 20]
RESULTS_CSV = ROOT / "Reports" / "grid_search_didi.csv"


def _apply(compression: int, rr: float, adx_min: int) -> None:
    config.COMPRESSION_MAX_PIPS = compression
    config.RR_RATIO = rr
    config.USE_ADX_FILTER = adx_min > 0
    config.ADX_MIN = adx_min


def _run_case(compression: int, rr: float, adx_min: int):
    from strategytester5.tester import StrategyTester

    _apply(compression, rr, adx_min)
    label = f"C{compression}_RR{rr}_ADX{adx_min}"
    tester = StrategyTester(
        tester_config={**config.BACKTEST, "bot_name": f"Didi Grid {label}"},
        mt5_instance=mt5,
        logging_level=logging.CRITICAL,
    )
    engine = DidiBotEngine(tester.simulated_mt5, symbols=config.BACKTEST["symbols"])
    stats = tester.run(engine.tick)
    wr = stats.profit_trades / stats.total_trades * 100 if stats.total_trades else 0
    return {
        "compression_pips": compression,
        "rr_ratio": rr,
        "adx_min": adx_min,
        "net_profit": round(stats.net_profit, 2),
        "profit_factor": round(stats.profit_factor, 2),
        "total_trades": stats.total_trades,
        "win_rate_pct": round(wr, 2),
        "max_dd_pct": round(stats.balance_drawdown_maximal, 2),
    }


def main() -> None:
    connect_mt5()
    combos = list(itertools.product(COMPRESSION_VALUES, RR_VALUES, ADX_MIN_VALUES))
    rows = []

    print(f"Didi grid | {len(combos)} combinacoes\n")
    t0 = time.time()
    for i, (c, rr, adx) in enumerate(combos, 1):
        print(f"[{i}/{len(combos)}] compress={c} RR={rr} ADX>={adx} ...", flush=True)
        row = _run_case(c, rr, adx)
        rows.append(row)
        print(f"    -> net={row['net_profit']:+.2f} trades={row['total_trades']} WR={row['win_rate_pct']:.1f}%", flush=True)

    rows.sort(key=lambda r: (r["net_profit"], r["profit_factor"]), reverse=True)
    RESULTS_CSV.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    print(f"\nResultados: {RESULTS_CSV}")
    print("Top 5:")
    for r in rows[:5]:
        print(
            f"  C={r['compression_pips']} RR={r['rr_ratio']} ADX={r['adx_min']} | "
            f"net={r['net_profit']:+.2f} trades={r['total_trades']} WR={r['win_rate_pct']:.1f}%"
        )
    positive = [r for r in rows if r["net_profit"] > 0 and r["total_trades"] >= 20]
    if positive:
        b = positive[0]
        print(f"\nMELHOR (>=20 trades): compress={b['compression_pips']} RR={b['rr_ratio']} ADX={b['adx_min']}")
    mt5.shutdown()


if __name__ == "__main__":
    main()
