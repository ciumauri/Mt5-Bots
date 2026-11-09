"""Grid de BE_RATIO — Cycles GOLD (magic 90015).

O perfil live usa BE_RATIO=1.0, mas o alvo fica em ~0.46R: o breakeven nunca
dispara antes do TP. Este grid mede o efeito de mover o SL mais cedo.

  ./run.sh cycles_bot/grid_be.py
  ./run.sh cycles_bot/grid_be.py --profile gold_cycles_v2 --from 01.01.2025 --to 31.12.2025
"""

from __future__ import annotations

import argparse
import csv
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import MetaTrader5 as mt5
import pandas as pd

from cycles_bot import config
from cycles_bot.profiles import apply, load
from cycles_bot.simulator import simulate_dataframe
from mt5_connect import connect_mt5

SYMBOL = "GOLD"
BE_RATIOS = (None, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5, 0.75, 1.0)
RESULTS_CSV = ROOT / "Reports" / "grid_be_cycles_gold.csv"


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Grid BE_RATIO — Cycles GOLD")
    p.add_argument("--profile", default="gold_cycles_v2")
    p.add_argument("--from", dest="start", default="01.01.2025")
    p.add_argument("--to", dest="end", default="01.11.2026 00:00")
    p.add_argument("--split", default="01.01.2026", help="Inicio do OOS")
    return p.parse_args()


def _parse_date(s: str) -> datetime:
    for fmt in ("%d.%m.%Y %H:%M", "%d.%m.%Y"):
        try:
            return datetime.strptime(s.strip(), fmt)
        except ValueError:
            continue
    raise ValueError(s)


def _load_bars(start: str, end: str) -> tuple[pd.DataFrame, float]:
    connect_mt5()
    if not mt5.symbol_select(SYMBOL, True):
        raise SystemExit(mt5.last_error())
    info = mt5.symbol_info(SYMBOL)
    point = float(info.point) if info else 0.01
    rates = mt5.copy_rates_range(SYMBOL, config.TIMEFRAME, _parse_date(start), _parse_date(end))
    mt5.shutdown()
    if rates is None or len(rates) == 0:
        raise SystemExit("Sem barras M15 no periodo")
    return pd.DataFrame(rates), point


def _metrics(trades) -> dict:
    if not trades:
        return {"trades": 0, "net": 0.0, "wr": 0.0, "pf": 0.0, "payoff": 0.0, "max_dd": 0.0}

    pnl = pd.Series([t.pnl_usd for t in trades])
    wins, losses = pnl[pnl > 0], pnl[pnl < 0]
    equity = pnl.cumsum()
    dd = (equity.cummax() - equity).max()
    return {
        "trades": len(trades),
        "net": round(pnl.sum(), 2),
        "wr": round((pnl > 0).mean() * 100, 1),
        "pf": round(wins.sum() / abs(losses.sum()), 2) if len(losses) and losses.sum() else 0.0,
        "payoff": round(wins.mean() / abs(losses.mean()), 2) if len(wins) and len(losses) else 0.0,
        "max_dd": round(float(dd), 2),
    }


def main() -> None:
    args = _parse_args()
    apply(load(args.profile))
    df, point = _load_bars(args.start, args.end)
    deposit = float(config.BACKTEST_RANGE["deposit"])
    split = pd.Timestamp(_parse_date(args.split))

    df_dt = pd.to_datetime(df["time"], unit="s")
    is_df = df[df_dt < split].reset_index(drop=True)
    oos_df = df[df_dt >= split].reset_index(drop=True)

    print(
        f"=== GRID BE_RATIO | {args.profile} | {SYMBOL} ===\n"
        f"{args.start} -> {args.end} | split OOS em {args.split}\n"
        f"IS={len(is_df)} barras | OOS={len(oos_df)} barras | deposito={deposit:.0f}\n"
    )
    header = (
        f"{'BE':>6} | {'tr':>4} {'net':>9} {'WR':>6} {'PF':>5} {'payoff':>6} {'maxDD':>8}"
        f" || {'tr':>4} {'net':>9} {'WR':>6} {'PF':>5}"
    )
    print(f"{'':>6} | {'--- IS (2025) ---':^44} || {'--- OOS (2026) ---':^30}")
    print(header)
    print("-" * len(header))

    rows = []
    for be in BE_RATIOS:
        is_trades, _ = simulate_dataframe(
            is_df, point=point, deposit=deposit, be_ratio=be
        )
        oos_trades, _ = simulate_dataframe(
            oos_df, point=point, deposit=deposit, be_ratio=be
        )
        m_is, m_oos = _metrics(is_trades), _metrics(oos_trades)
        label = "off" if be is None else f"{be:.2f}"
        print(
            f"{label:>6} | {m_is['trades']:>4} {m_is['net']:>+9.2f} {m_is['wr']:>5.1f}% "
            f"{m_is['pf']:>5.2f} {m_is['payoff']:>6.2f} {m_is['max_dd']:>8.2f}"
            f" || {m_oos['trades']:>4} {m_oos['net']:>+9.2f} {m_oos['wr']:>5.1f}% {m_oos['pf']:>5.2f}"
        )
        rows.append(
            {
                "be_ratio": label,
                **{f"is_{k}": v for k, v in m_is.items()},
                **{f"oos_{k}": v for k, v in m_oos.items()},
            }
        )

    RESULTS_CSV.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"\nCSV -> {RESULTS_CSV}")


if __name__ == "__main__":
    main()
