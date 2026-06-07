"""Grid search ORB M15 — US30Cash (IS 2025 + validacao OOS 2026).

  ./run.sh orb_bot/grid_search.py

Eixos: RANGE_MINUTES, ENTRY_TYPE, PAYOFF_RR, USE_VOLUME_FILTER (24 combos).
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

from mt5_connect import connect_mt5
from orb_bot import config
from orb_bot.engine import ORBEngine

SYMBOL = "US30Cash"
RANGE_VALUES = (15, 30)
ENTRY_VALUES = ("MARKET_CLOSE", "STOP_ORDER")
RR_VALUES = (2.0, 3.0, 4.0)
VOLUME_VALUES = (True, False)
TOP_N_OOS = 5
MIN_TRADES_IS = 15

IS_RANGE = ("01.01.2025", "31.12.2025 23:59")
OOS_RANGE = ("01.01.2026", "01.06.2026 00:00")
RESULTS_CSV = ROOT / "Reports" / "grid_search_orb_us30.csv"


def _apply(range_min: int, entry_type: str, rr: float, vol_filter: bool) -> None:
    config.RANGE_MINUTES = range_min
    config.ENTRY_TYPE = entry_type
    config.PAYOFF_RR = rr
    config.USE_VOLUME_FILTER = vol_filter


def _tester_cfg(bot_name: str, start: str, end: str) -> dict:
    return {
        "bot_name": bot_name,
        "symbols": [SYMBOL],
        "timeframe": "M15",
        "start_date": start,
        "end_date": end,
        "modelling": config.BACKTEST_RANGE["modelling"],
        "leverage": config.BACKTEST_RANGE["leverage"],
        "deposit": config.BACKTEST_RANGE["deposit"],
    }


def _run(range_min: int, entry_type: str, rr: float, vol_filter: bool, start: str, end: str, tag: str):
    from strategytester5.tester import StrategyTester

    _apply(range_min, entry_type, rr, vol_filter)
    label = f"R{range_min}_{entry_type[:4]}_RR{rr}_V{int(vol_filter)}"
    tester = StrategyTester(
        tester_config=_tester_cfg(f"ORB Grid {label} {tag}", start, end),
        mt5_instance=mt5,
        logging_level=logging.CRITICAL,
    )
    engine = ORBEngine(tester.simulated_mt5, symbols=[SYMBOL])
    stats = tester.run(engine.tick)
    wr = stats.profit_trades / stats.total_trades * 100 if stats.total_trades else 0.0
    return {
        "range_minutes": range_min,
        "entry_type": entry_type,
        "payoff_rr": rr,
        "volume_filter": vol_filter,
        "net_profit": round(stats.net_profit, 2),
        "profit_factor": round(stats.profit_factor, 2),
        "total_trades": stats.total_trades,
        "win_rate_pct": round(wr, 2),
        "max_dd_pct": round(stats.balance_drawdown_relative, 2),
    }


def main() -> None:
    connect_mt5()
    combos = list(itertools.product(RANGE_VALUES, ENTRY_VALUES, RR_VALUES, VOLUME_VALUES))
    is_start, is_end = IS_RANGE
    oos_start, oos_end = OOS_RANGE

    print(f"ORB US30Cash grid | {len(combos)} combos | IS {is_start} -> {is_end}\n")
    t0 = time.time()
    is_rows = []

    for i, (r, entry, rr, vf) in enumerate(combos, 1):
        print(f"[{i}/{len(combos)}] R={r}m entry={entry} RR={rr} vol={vf} ...", flush=True)
        row = _run(r, entry, rr, vf, is_start, is_end, "IS2025")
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

    print(f"\nTop {TOP_N_OOS} no IS (min {MIN_TRADES_IS} trades) -> OOS 2026:\n")
    final_rows = list(is_rows)
    oos_winners = []

    for r in top:
        oos = _run(r["range_minutes"], r["entry_type"], r["payoff_rr"], r["volume_filter"], oos_start, oos_end, "OOS2026")
        oos["period"] = "OOS2026"
        final_rows.append(oos)
        both_pos = r["net_profit"] > 0 and oos["net_profit"] > 0
        mark = "OK" if both_pos else "FAIL"
        print(
            f"  [{mark}] R={r['range_minutes']}m {r['entry_type']} RR={r['payoff_rr']} vol={r['volume_filter']} | "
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
            f"  RANGE_MINUTES={b['range_minutes']} ENTRY_TYPE={b['entry_type']} "
            f"PAYOFF_RR={b['payoff_rr']} VOLUME_FILTER={b['volume_filter']}\n"
            f"  IS:  net={b['net_profit']:+.2f} trades={b['total_trades']} WR={b['win_rate_pct']:.1f}%\n"
            f"  OOS: net={b['oos_net']:+.2f} trades={b['oos_trades']}"
        )
    else:
        print("Nenhum combo positivo em IS e OOS.")

    mt5.shutdown()


if __name__ == "__main__":
    main()
