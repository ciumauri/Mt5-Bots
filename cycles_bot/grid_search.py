"""Grid search — limiar de fatiamento CA (Variante C).

  ./run.sh cycles_bot/grid_search.py
  ./run.sh cycles_bot/grid_search.py --from 01.01.2024 --to 31.12.2025
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import MetaTrader5 as mt5
import pandas as pd

from cycles_bot import config
from cycles_bot.profiles import apply, load
from cycles_bot.simulator import simulate_dataframe, trades_to_validation_df
from mt5_connect import connect_mt5
from portfolio.validation_engine import PortfolioValidationEngine

SYMBOL = "GOLD"
THRESHOLDS = tuple(range(400, 801, 100))
RESULTS_CSV = ROOT / "Reports" / "grid_search_cycles_gold.csv"


def _parse_args():
    import argparse

    p = argparse.ArgumentParser(description="Grid fatiamento CA — Cycles GOLD")
    p.add_argument("--from", dest="start", default=config.BACKTEST_RANGE["start_date"])
    p.add_argument("--to", dest="end", default=config.BACKTEST_RANGE["end_date"])
    p.add_argument("--profile", default="gold_cycles")
    return p.parse_args()


def _parse_date(s: str):
    from datetime import datetime

    for fmt in ("%d.%m.%Y %H:%M", "%d.%m.%Y"):
        try:
            return datetime.strptime(s.strip(), fmt)
        except ValueError:
            continue
    raise ValueError(s)


def _load_bars(start: str, end: str) -> pd.DataFrame:
    connect_mt5()
    if not mt5.symbol_select(SYMBOL, True):
        raise SystemExit(mt5.last_error())
    info = mt5.symbol_info(SYMBOL)
    point = float(info.point) if info else 0.01
    s, e = _parse_date(start), _parse_date(end)
    rates = mt5.copy_rates_range(SYMBOL, config.TIMEFRAME, s, e)
    if rates is None or len(rates) == 0:
        raw = mt5.copy_rates_from_pos(SYMBOL, config.TIMEFRAME, 0, 120_000)
        if raw is None:
            raise SystemExit("Sem dados M15")
        df_tmp = pd.DataFrame(raw)
        df_tmp["_dt"] = pd.to_datetime(df_tmp["time"], unit="s")
        mask = (df_tmp["_dt"] >= pd.Timestamp(s)) & (df_tmp["_dt"] <= pd.Timestamp(e))
        rates = df_tmp.loc[mask].drop(columns="_dt").to_records(index=False)
    mt5.shutdown()
    return pd.DataFrame(rates), point


def main() -> None:
    args = _parse_args()
    apply(load(args.profile))
    df, point = _load_bars(args.start, args.end)
    deposit = float(config.BACKTEST_RANGE["deposit"])

    print(
        f"=== GRID CYCLES FATIAMENTO | {args.profile} ===\n"
        f"{args.start} -> {args.end} | limiares={THRESHOLDS}\n"
    )

    rows: list[dict] = []
    for thresh in THRESHOLDS:
        trades, balance = simulate_dataframe(
            df, point=point, deposit=deposit, max_ca_points=float(thresh)
        )
        net = balance - deposit
        wr = 100.0 * sum(1 for t in trades if t.pnl_usd > 0) / len(trades) if trades else 0.0
        val_df = trades_to_validation_df(trades)
        curve = PortfolioValidationEngine(val_df, deposit=deposit).analisar_estagnacao_e_metricas()
        mc = PortfolioValidationEngine(val_df, deposit=deposit).simular_monte_carlo()
        pf = curve.get("fator_lucro_bruto", 0.0) if curve else 0.0
        mc95 = mc.get("mc_expected_drawdown_95ci", 0.0) * 100 if mc else 0.0
        rows.append(
            {
                "max_ca_points": thresh,
                "net_usd": round(net, 2),
                "trades": len(trades),
                "win_rate_pct": round(wr, 1),
                "profit_factor": round(pf, 2),
                "mc_dd_95_pct": round(mc95, 2),
                "viradas": sum(1 for t in trades if t.is_virada),
            }
        )
        print(
            f"  CA<={thresh:4.0f} | net={net:+8.0f} | trades={len(trades):4d} | "
            f"WR={wr:4.1f}% | PF={pf:.2f} | MC95={mc95:5.1f}%"
        )

    RESULTS_CSV.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"\nCSV: {RESULTS_CSV}")


if __name__ == "__main__":
    main()
