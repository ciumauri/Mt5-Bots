"""Grid search Breakout H1 — GOLD (IS 2025 + validacao OOS 2026).

  ./run.sh breakout_bot/grid_search.py

Otimiza no In-Sample 2025; top N combos sao testados no OOS 2026.
"""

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

from breakout_bot import config
from breakout_bot.engine import BreakoutEngine
from mt5_connect import connect_mt5

SYMBOL = "GOLD"
WINDOW_VALUES = [18, 24, 30, 36]
SHIFT_VALUES = [1, 2, 3]
RR_VALUES = [1.5, 2.0, 2.5, 3.0]
VOLUME_FILTER_VALUES = [True, False]
TOP_N_OOS = 5
MIN_TRADES_IS = 10

IS_RANGE = ("01.01.2025", "31.12.2025 23:59")
OOS_RANGE = ("01.01.2026", "01.06.2026 00:00")
RESULTS_CSV = ROOT / "Reports" / "grid_search_breakout_gold.csv"


def _apply(window: int, shift: int, rr: float, vol_filter: bool) -> None:
    config.WINDOW = window
    config.SHIFT = shift
    config.RR_RATIO = rr
    config.USE_VOLUME_FILTER = vol_filter


def _tester_cfg(bot_name: str, start: str, end: str) -> dict:
    return {
        "bot_name": bot_name,
        "symbols": [SYMBOL],
        "timeframe": "H1",
        "start_date": start,
        "end_date": end,
        "modelling": config.BACKTEST_RANGE["modelling"],
        "leverage": config.BACKTEST_RANGE["leverage"],
        "deposit": config.BACKTEST_RANGE["deposit"],
    }


def _run(window: int, shift: int, rr: float, vol_filter: bool, start: str, end: str, tag: str):
    from strategytester5.tester import StrategyTester

    _apply(window, shift, rr, vol_filter)
    label = f"W{window}_S{shift}_RR{rr}_V{int(vol_filter)}"
    tester = StrategyTester(
        tester_config=_tester_cfg(f"Breakout Grid {label} {tag}", start, end),
        mt5_instance=mt5,
        logging_level=logging.CRITICAL,
    )
    engine = BreakoutEngine(tester.simulated_mt5, symbols=[SYMBOL])
    stats = tester.run(engine.tick)
    wr = stats.profit_trades / stats.total_trades * 100 if stats.total_trades else 0.0
    return {
        "window": window,
        "shift": shift,
        "rr_ratio": rr,
        "volume_filter": vol_filter,
        "net_profit": round(stats.net_profit, 2),
        "profit_factor": round(stats.profit_factor, 2),
        "total_trades": stats.total_trades,
        "win_rate_pct": round(wr, 2),
        "max_dd_pct": round(stats.balance_drawdown_maximal, 2),
    }


def main() -> None:
    connect_mt5()
    combos = list(itertools.product(WINDOW_VALUES, SHIFT_VALUES, RR_VALUES, VOLUME_FILTER_VALUES))
    is_start, is_end = IS_RANGE
    oos_start, oos_end = OOS_RANGE

    print(f"Breakout GOLD grid | {len(combos)} combos | IS {is_start} -> {is_end}\n")
    t0 = time.time()
    is_rows = []

    for i, (w, s, rr, vf) in enumerate(combos, 1):
        print(f"[{i}/{len(combos)}] W={w} S={s} RR={rr} vol={vf} ...", flush=True)
        row = _run(w, s, rr, vf, is_start, is_end, "IS2025")
        row["period"] = "IS2025"
        is_rows.append(row)
        print(
            f"    -> net={row['net_profit']:+.2f} trades={row['total_trades']} "
            f"WR={row['win_rate_pct']:.1f}% DD={row['max_dd_pct']:.2f}%",
            flush=True,
        )

    eligible = [r for r in is_rows if r["total_trades"] >= MIN_TRADES_IS]
    eligible.sort(key=lambda r: (r["net_profit"], r["profit_factor"]), reverse=True)
    top = eligible[:TOP_N_OOS]

    print(f"\nTop {TOP_N_OOS} no IS (min {MIN_TRADES_IS} trades) -> validacao OOS 2026:\n")
    final_rows = list(is_rows)
    oos_winners = []

    for r in top:
        oos = _run(r["window"], r["shift"], r["rr_ratio"], r["volume_filter"], oos_start, oos_end, "OOS2026")
        oos["period"] = "OOS2026"
        final_rows.append(oos)
        both_pos = r["net_profit"] > 0 and oos["net_profit"] > 0
        mark = "OK" if both_pos else "FAIL"
        print(
            f"  [{mark}] W={r['window']} S={r['shift']} RR={r['rr_ratio']} vol={r['volume_filter']} | "
            f"IS={r['net_profit']:+.2f} OOS={oos['net_profit']:+.2f} "
            f"trades IS/OOS={r['total_trades']}/{oos['total_trades']}",
            flush=True,
        )
        if both_pos:
            oos_winners.append({**r, "oos_net": oos["net_profit"], "oos_trades": oos["total_trades"]})

    RESULTS_CSV.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS_CSV.open("w", newline="", encoding="utf-8") as f:
        fields = list(final_rows[0].keys())
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(final_rows)

    elapsed = time.time() - t0
    print(f"\nConcluido em {elapsed / 60:.1f} min. CSV: {RESULTS_CSV}\n")

    if oos_winners:
        oos_winners.sort(key=lambda r: (r["oos_net"] + r["net_profit"], r["net_profit"]), reverse=True)
        b = oos_winners[0]
        print(
            "MELHOR (IS+OOS positivos):\n"
            f"  WINDOW={b['window']} SHIFT={b['shift']} RR={b['rr_ratio']} "
            f"VOLUME_FILTER={b['volume_filter']}\n"
            f"  IS:  net={b['net_profit']:+.2f} trades={b['total_trades']} WR={b['win_rate_pct']:.1f}%\n"
            f"  OOS: net={b['oos_net']:+.2f} trades={b['oos_trades']}"
        )
    else:
        print("Nenhum combo positivo em IS e OOS. Manter params default (W=24 S=2 RR=2.0 vol=True).")

    mt5.shutdown()


if __name__ == "__main__":
    main()
