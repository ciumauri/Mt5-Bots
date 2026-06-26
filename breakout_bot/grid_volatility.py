"""Grid search volatilidade Breakout GOLD — W/S/RR locked, varia filtros vol/ATR.

  ./run.sh breakout_bot/grid_volatility.py --profile gold_locked
  ./run.sh breakout_bot/grid_volatility.py --profile gold_locked --from 01.01.2024 --to 25.06.2026
"""

from __future__ import annotations

import argparse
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
from breakout_bot.profiles import apply, load
from breakout_bot.profiles import core as breakout_core
from mt5_connect import connect_mt5

SYMBOL = "GOLD"
VOL_SPIKE_VALUES = (0.8, 1.0, 1.2, 1.5, 2.0)
ATR_CEILING_VALUES = (None, 1.25, 1.5)
MIN_RANGE_ATR_VALUES = (0.0, 0.75, 1.0)
RESULTS_CSV = ROOT / "Reports" / "grid_volatility_breakout_gold.csv"


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Grid volatilidade Breakout GOLD")
    p.add_argument("--profile", default="gold_locked")
    p.add_argument("--from", dest="start_date", default="01.01.2024")
    p.add_argument("--to", dest="end_date", default="25.06.2026 23:59")
    return p.parse_args()


def _apply_combo(vol_filter: bool, spike: float, ceiling, range_mult: float) -> None:
    config.USE_VOLUME_FILTER = vol_filter
    config.VOL_SPIKE_MIN = spike if vol_filter else 0.0
    config.ATR_CEILING_RATIO = ceiling
    config.MIN_RANGE_ATR_MULT = range_mult


def _tester_cfg(label: str, start: str, end: str) -> dict:
    return {
        "bot_name": f"Breakout VolGrid {label}",
        "symbols": [SYMBOL],
        "timeframe": "H1",
        "start_date": start,
        "end_date": end,
        "modelling": breakout_core.BACKTEST_RANGE["modelling"],
        "leverage": breakout_core.BACKTEST_RANGE["leverage"],
        "deposit": breakout_core.BACKTEST_RANGE["deposit"],
    }


def _run_combo(
    vol_filter: bool,
    spike: float,
    ceiling,
    range_mult: float,
    start: str,
    end: str,
) -> dict:
    from strategytester5.tester import StrategyTester

    _apply_combo(vol_filter, spike, ceiling, range_mult)
    ceil_tag = "off" if ceiling is None else str(ceiling)
    label = f"V{int(vol_filter)}_sp{spike}_ceil{ceil_tag}_rng{range_mult}"

    tester = StrategyTester(
        tester_config=_tester_cfg(label, start, end),
        mt5_instance=mt5,
        logging_level=logging.CRITICAL,
    )
    engine = BreakoutEngine(tester.simulated_mt5, symbols=[SYMBOL])
    stats = tester.run(engine.tick)
    wr = stats.profit_trades / stats.total_trades * 100 if stats.total_trades else 0.0
    gp = stats.gross_profit
    gl = abs(stats.gross_loss) if stats.gross_loss else 0
    pf = gp / gl if gl > 0 else float("inf")

    return {
        "volume_filter": vol_filter,
        "vol_spike_min": spike if vol_filter else None,
        "atr_ceiling_ratio": ceiling,
        "min_range_atr_mult": range_mult,
        "net_profit": round(stats.net_profit, 2),
        "profit_factor": round(pf, 2) if pf != float("inf") else 999.0,
        "total_trades": stats.total_trades,
        "win_rate_pct": round(wr, 2),
        "max_dd_pct": round(stats.balance_drawdown_relative, 2),
    }


def main() -> None:
    args = _parse_args()
    apply(load(args.profile))
    locked_w, locked_s, locked_rr = config.WINDOW, config.SHIFT, config.RR_RATIO

    combos = [
        (True, spike, ceil, rng)
        for spike, ceil, rng in itertools.product(
            VOL_SPIKE_VALUES, ATR_CEILING_VALUES, MIN_RANGE_ATR_VALUES
        )
    ]
    combos.append((False, 0.0, None, 0.0))

    connect_mt5()
    print(
        f"=== GRID VOLATILIDADE Breakout GOLD [{args.profile}] ===\n"
        f"Fixo: W={locked_w} S={locked_s} RR={locked_rr} | "
        f"{args.start_date} -> {args.end_date}\n"
        f"{len(combos)} combos\n"
    )

    t0 = time.time()
    rows: list[dict] = []
    baseline: dict | None = None

    for i, (vol_f, spike, ceil, rng) in enumerate(combos, 1):
        row = _run_combo(vol_f, spike, ceil, rng, args.start_date, args.end_date)
        rows.append(row)
        if vol_f and spike == 1.0 and ceil is None and rng == 0.0:
            baseline = row
        tag = " [LOCKED baseline]" if (vol_f and spike == 1.0 and ceil is None and rng == 0.0) else ""
        print(
            f"[{i}/{len(combos)}] vol={vol_f} spike={spike} ceil={ceil} rng={rng}{tag} -> "
            f"net={row['net_profit']:+.2f} trades={row['total_trades']} "
            f"WR={row['win_rate_pct']:.1f}% PF={row['profit_factor']:.2f} DD={row['max_dd_pct']:.2f}%",
            flush=True,
        )

    rows.sort(key=lambda r: (r["net_profit"], r["profit_factor"]), reverse=True)

    RESULTS_CSV.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    print(f"\nConcluido em {(time.time() - t0) / 60:.1f} min. CSV: {RESULTS_CSV}\n")
    print("=== TOP 5 COMBOS (net) ===")
    print(f"{'vol':>4} {'spike':>6} {'ceil':>6} {'rng':>5} {'net':>10} {'tr':>4} {'WR%':>6} {'PF':>6} {'DD%':>6}")
    print("-" * 62)
    for r in rows[:5]:
        ceil_s = "off" if r["atr_ceiling_ratio"] is None else f"{r['atr_ceiling_ratio']:.2f}"
        spike_s = "-" if r["vol_spike_min"] is None else f"{r['vol_spike_min']:.1f}"
        print(
            f"{str(r['volume_filter']):>4} {spike_s:>6} {ceil_s:>6} {r['min_range_atr_mult']:>5.2f} "
            f"{r['net_profit']:>+10.2f} {r['total_trades']:>4} {r['win_rate_pct']:>5.1f}% "
            f"{r['profit_factor']:>6.2f} {r['max_dd_pct']:>5.2f}%"
        )

    if baseline:
        print(
            f"\nBaseline locked (vol=True spike=1.0): net={baseline['net_profit']:+.2f} "
            f"trades={baseline['total_trades']} PF={baseline['profit_factor']:.2f}"
        )

    mt5.shutdown()


if __name__ == "__main__":
    main()
