"""Grid sensibilidade ORB US30 — MIN_BOX × PAYOFF_RR × EOD (one-at-a-time).

Período acumulado 2024–2026; baseline = us30_trend_h1 locked params.

  ./run.sh orb_bot/grid_sensitivity.py
  ./run.sh orb_bot/grid_sensitivity.py --quiet
"""

from __future__ import annotations

import argparse
import csv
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
from orb_bot.profiles import apply, load
from orb_bot.profiles import core as orb_core

SYMBOL = "US30Cash"
DEFAULT_START = "01.01.2024"
DEFAULT_END = "25.06.2026 23:59"
RESULTS_CSV = ROOT / "Reports" / "grid_sensitivity_orb_us30.csv"

# Baseline us30_trend_h1
BASE_MIN_BOX = 0.0
BASE_RR = 2.0
BASE_EOD = (23, 0)

MIN_BOX_VALUES = (0, 80, 100, 120)
RR_VALUES = (2.0, 2.5, 3.0)
EOD_VALUES = ((22, 0), (23, 0), (23, 30))


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Grid sensibilidade ORB US30")
    p.add_argument("--from", dest="start_date", default=DEFAULT_START)
    p.add_argument("--to", dest="end_date", default=DEFAULT_END)
    p.add_argument("--profile", default="us30_trend_h1")
    p.add_argument("--quiet", action="store_true")
    p.add_argument("--resume", action="store_true", help="Pula combos ja no CSV")
    return p.parse_args()


def _apply_params(
    *,
    min_box: float = BASE_MIN_BOX,
    payoff_rr: float = BASE_RR,
    eod_hour: int = BASE_EOD[0],
    eod_minute: int = BASE_EOD[1],
) -> None:
    config.MIN_BOX_POINTS = min_box
    config.PAYOFF_RR = payoff_rr
    config.EOD_HOUR = eod_hour
    config.EOD_MINUTE = eod_minute


def _tester_cfg(label: str, start: str, end: str) -> dict:
    return {
        "bot_name": f"ORB SensGrid {label}",
        "symbols": [SYMBOL],
        "timeframe": "M15",
        "start_date": start,
        "end_date": end,
        "modelling": orb_core.BACKTEST_RANGE["modelling"],
        "leverage": orb_core.BACKTEST_RANGE["leverage"],
        "deposit": orb_core.BACKTEST_RANGE["deposit"],
    }


def _run_once(
    start: str,
    end: str,
    *,
    axis: str,
    value_label: str,
    min_box: float,
    payoff_rr: float,
    eod_hour: int,
    eod_minute: int,
    quiet: bool,
) -> dict:
    from strategytester5.tester import StrategyTester

    _apply_params(min_box=min_box, payoff_rr=payoff_rr, eod_hour=eod_hour, eod_minute=eod_minute)
    label = f"{axis}_{value_label}"

    tester = StrategyTester(
        tester_config=_tester_cfg(label, start, end),
        mt5_instance=mt5,
        logging_level=logging.CRITICAL if quiet else logging.WARNING,
    )
    engine = ORBEngine(tester.simulated_mt5, symbols=[SYMBOL])
    stats = tester.run(engine.tick)
    wr = 100.0 * stats.profit_trades / stats.total_trades if stats.total_trades else 0.0
    gl = abs(stats.gross_loss) if stats.gross_loss else 0.0
    pf = stats.gross_profit / gl if gl > 0 else 0.0

    return {
        "axis": axis,
        "value": value_label,
        "min_box_pts": min_box,
        "payoff_rr": payoff_rr,
        "eod_hour": eod_hour,
        "eod_minute": eod_minute,
        "net_profit": round(stats.net_profit, 2),
        "profit_factor": round(pf, 2),
        "total_trades": stats.total_trades,
        "win_rate_pct": round(wr, 1),
        "max_dd_pct": round(stats.balance_drawdown_relative, 2),
        "is_baseline": axis == "baseline",
    }


def _eod_label(h: int, m: int) -> str:
    return f"{h:02d}:{m:02d}"


def _load_existing() -> list[dict]:
    if not RESULTS_CSV.exists():
        return []
    import csv as csvmod

    with RESULTS_CSV.open(encoding="utf-8") as f:
        return list(csvmod.DictReader(f))


def _combo_key(row: dict) -> tuple:
    return (
        row.get("axis", ""),
        row.get("value", ""),
        str(row.get("min_box_pts", "")),
        str(row.get("payoff_rr", "")),
        str(row.get("eod_hour", "")),
        str(row.get("eod_minute", "")),
    )


def _append_csv(row: dict) -> None:
    RESULTS_CSV.parent.mkdir(parents=True, exist_ok=True)
    fields = list(row.keys())
    write_header = not RESULTS_CSV.exists() or RESULTS_CSV.stat().st_size == 0
    with RESULTS_CSV.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if write_header:
            w.writeheader()
        w.writerow(row)


def _already_done(existing: list[dict], axis: str, value: str, **params) -> bool:
    for r in existing:
        if r.get("axis") != axis or r.get("value") != value:
            continue
        ok = True
        for k, v in params.items():
            rv, vv = r.get(k), v
            try:
                if float(rv) != float(vv):
                    ok = False
                    break
            except (TypeError, ValueError):
                if str(rv) != str(vv):
                    ok = False
                    break
        if ok:
            return True
    return False


def _print_section(title: str, rows: list[dict], baseline: dict) -> None:
    print(f"\n=== {title} ===")
    print(f"{'Valor':<12} {'Net $':>10} {'Trades':>7} {'WR%':>6} {'PF':>6} {'DD%':>6} {'ΔNet':>10}")
    print("-" * 62)
    base_net = float(baseline["net_profit"])
    for r in rows:
        net = float(r["net_profit"])
        delta = net - base_net
        mark = " *" if r.get("is_baseline") else ""
        val = r["value"]
        print(
            f"{val:<12} {net:>+10.0f} {int(r['total_trades']):>7} "
            f"{float(r['win_rate_pct']):>5.1f}% {float(r['profit_factor']):>6.2f} "
            f"{float(r['max_dd_pct']):>5.2f}% {delta:>+10.0f}{mark}"
        )


def main() -> None:
    args = _parse_args()
    apply(load(args.profile))

    print("=== ORB SENSITIVITY GRID [us30_trend_h1] ===")
    print(
        f"Periodo: {args.start_date} -> {args.end_date} | "
        f"baseline: MIN_BOX={BASE_MIN_BOX} RR={BASE_RR} EOD={_eod_label(*BASE_EOD)}"
    )

    connect_mt5()
    t0 = time.time()
    existing = _load_existing() if args.resume else []
    if args.resume and existing and RESULTS_CSV.exists():
        print(f"Resume: {len(existing)} combo(s) no CSV\n")
    elif not args.resume and RESULTS_CSV.exists():
        RESULTS_CSV.unlink()

    all_rows: list[dict] = list(existing)
    baseline = next((r for r in existing if r.get("axis") == "baseline"), None)

    if baseline is None:
        print("[0/10] Baseline...", flush=True)
        baseline = _run_once(
            args.start_date,
            args.end_date,
            axis="baseline",
            value_label="base",
            min_box=BASE_MIN_BOX,
            payoff_rr=BASE_RR,
            eod_hour=BASE_EOD[0],
            eod_minute=BASE_EOD[1],
            quiet=args.quiet,
        )
        all_rows.append(baseline)
        _append_csv(baseline)
        print(
            f"    -> net={baseline['net_profit']:+.0f} trades={baseline['total_trades']} "
            f"PF={baseline['profit_factor']:.2f} DD={baseline['max_dd_pct']:.2f}%",
            flush=True,
        )

    min_box_rows: list[dict] = []
    for i, mb in enumerate(MIN_BOX_VALUES, 1):
        tag = "off" if mb == 0 else str(int(mb))
        if args.resume and _already_done(
            existing, "min_box", tag,
            min_box_pts=mb, payoff_rr=BASE_RR, eod_hour=BASE_EOD[0], eod_minute=BASE_EOD[1],
        ):
            row = next(r for r in existing if r.get("axis") == "min_box" and r.get("value") == tag)
            min_box_rows.append(row)
            print(f"[skip] MIN_BOX={tag} (CSV)", flush=True)
            continue
        print(f"[{i}/10] MIN_BOX={tag}...", flush=True)
        row = _run_once(
            args.start_date,
            args.end_date,
            axis="min_box",
            value_label=tag,
            min_box=mb,
            payoff_rr=BASE_RR,
            eod_hour=BASE_EOD[0],
            eod_minute=BASE_EOD[1],
            quiet=args.quiet,
        )
        if mb == BASE_MIN_BOX:
            row["is_baseline"] = True
        min_box_rows.append(row)
        all_rows.append(row)
        _append_csv(row)
        print(
            f"    -> net={row['net_profit']:+.0f} trades={row['total_trades']} PF={row['profit_factor']:.2f}",
            flush=True,
        )

    rr_rows: list[dict] = []
    for i, rr in enumerate(RR_VALUES, 1):
        if args.resume and _already_done(
            existing, "payoff_rr", str(rr),
            min_box_pts=BASE_MIN_BOX, payoff_rr=rr, eod_hour=BASE_EOD[0], eod_minute=BASE_EOD[1],
        ):
            row = next(r for r in existing if r.get("axis") == "payoff_rr" and r.get("value") == str(rr))
            rr_rows.append(row)
            print(f"[skip] PAYOFF_RR={rr} (CSV)", flush=True)
            continue
        print(f"[{i+4}/10] PAYOFF_RR={rr}...", flush=True)
        row = _run_once(
            args.start_date,
            args.end_date,
            axis="payoff_rr",
            value_label=str(rr),
            min_box=BASE_MIN_BOX,
            payoff_rr=rr,
            eod_hour=BASE_EOD[0],
            eod_minute=BASE_EOD[1],
            quiet=args.quiet,
        )
        if rr == BASE_RR:
            row["is_baseline"] = True
        rr_rows.append(row)
        all_rows.append(row)
        _append_csv(row)
        print(
            f"    -> net={row['net_profit']:+.0f} trades={row['total_trades']} PF={row['profit_factor']:.2f}",
            flush=True,
        )

    eod_rows: list[dict] = []
    for i, (eh, em) in enumerate(EOD_VALUES, 1):
        tag = _eod_label(eh, em)
        if args.resume and _already_done(
            existing, "eod", tag,
            min_box_pts=BASE_MIN_BOX, payoff_rr=BASE_RR, eod_hour=eh, eod_minute=em,
        ):
            row = next(r for r in existing if r.get("axis") == "eod" and r.get("value") == tag)
            eod_rows.append(row)
            print(f"[skip] EOD={tag} (CSV)", flush=True)
            continue
        print(f"[{i+7}/10] EOD={tag}...", flush=True)
        row = _run_once(
            args.start_date,
            args.end_date,
            axis="eod",
            value_label=tag,
            min_box=BASE_MIN_BOX,
            payoff_rr=BASE_RR,
            eod_hour=eh,
            eod_minute=em,
            quiet=args.quiet,
        )
        if (eh, em) == BASE_EOD:
            row["is_baseline"] = True
        eod_rows.append(row)
        all_rows.append(row)
        _append_csv(row)
        print(
            f"    -> net={row['net_profit']:+.0f} trades={row['total_trades']} PF={row['profit_factor']:.2f}",
            flush=True,
        )

    mt5.shutdown()
    elapsed = time.time() - t0

    # Rebuild section rows from all_rows if resume left gaps
    if not min_box_rows:
        min_box_rows = [r for r in all_rows if r.get("axis") == "min_box"]
    if not rr_rows:
        rr_rows = [r for r in all_rows if r.get("axis") == "payoff_rr"]
    if not eod_rows:
        eod_rows = [r for r in all_rows if r.get("axis") == "eod"]
    baseline = next(r for r in all_rows if r.get("axis") == "baseline")

    _print_section("EIXO 1 — MIN_BOX_POINTS (skip dia se range < N)", min_box_rows, baseline)
    _print_section("EIXO 2 — PAYOFF_RR", rr_rows, baseline)
    _print_section("EIXO 3 — EOD (hora XM)", eod_rows, baseline)

    def _best(rows: list[dict]) -> dict:
        return max(rows, key=lambda r: (float(r["profit_factor"]), float(r["net_profit"])))

    if min_box_rows and rr_rows and eod_rows:
        b1, b2, b3 = _best(min_box_rows), _best(rr_rows), _best(eod_rows)
        print("\n--- MELHOR POR EIXO (PF, depois Net) ---")
        print(f"  MIN_BOX:  {b1['value']} -> net={float(b1['net_profit']):+.0f} PF={float(b1['profit_factor']):.2f}")
        print(f"  RR:       {b2['value']} -> net={float(b2['net_profit']):+.0f} PF={float(b2['profit_factor']):.2f}")
        print(f"  EOD:      {b3['value']} -> net={float(b3['net_profit']):+.0f} PF={float(b3['profit_factor']):.2f}")

    print("\n--- GOVERNANCA ---")
    print("  Perfil live us30_trend_h1 inalterado ate promocao explicita.")
    print("  Sugestao: so migrar param se bater baseline em Net E PF sem inflar DD.")
    print(f"\nConcluido em {elapsed / 60:.1f} min. CSV: {RESULTS_CSV}")


if __name__ == "__main__":
    main()
