"""Exporta CSVs de validacao DQ para momentum_xm (Cap.08/10).

  ./run.sh momentum_bot/export_validation.py
  ./run.sh momentum_bot/export_validation.py --profile xm_broad
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd

from momentum_bot import config
from momentum_bot.backtest_simple import backtest_momentum_simple
from momentum_bot.benchmark_xm import benchmark_returns as resolve_bench_returns
from momentum_bot.data import monthly_returns
from momentum_bot.profiles import apply, load
from momentum_bot.signals import build_signals
from portfolio.validation_engine import PortfolioValidationEngine

OUT_DIR = ROOT / "ValidationExports"
SLUG = "momentum_xm"

_PERIODS = {
    "is2025": ("2025-01-01", "2025-12-31"),
    "oos2026": ("2026-01-01", "2026-06-30"),
    "is2018_2024": ("2018-03-01", "2024-12-31"),
}


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Export validation CSV momentum XM")
    p.add_argument("--profile", default="xm_broad")
    return p.parse_args()


def _results_to_csv(results: pd.DataFrame, start: str, end: str) -> pd.DataFrame:
    sub = results.loc[start:end].copy()
    return pd.DataFrame(
        {
            "date": sub.index,
            "pnl_percent": sub["Strategy_Return"].astype(float).values,
        }
    )


def main() -> None:
    args = _parse_args()
    apply(load(args.profile))

    if not config.PKL_MONTHLY.is_file():
        raise SystemExit(f"Cache ausente: {config.PKL_MONTHLY} — rode build_cache_mt5 primeiro.")

    panel = pd.read_pickle(config.PKL_MONTHLY)
    _, _, top = build_signals(panel)
    rets = monthly_returns(panel)
    bench, col = resolve_bench_returns(panel, config.BENCHMARK)
    results = backtest_momentum_simple(top, rets, bench)
    print(f"[export_validation] painel {panel.shape[1]} simbolos | benchmark={col}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for key, (start, end) in _PERIODS.items():
        csv = _results_to_csv(results, start, end)
        path = OUT_DIR / f"{SLUG}_{key}.csv"
        csv.to_csv(path, index=False)
        v = PortfolioValidationEngine(csv).veredito()
        label = "APROVADA" if v.get("aprovada") else "REJEITADA"
        print(f"  {path.name}: {len(csv)} meses | {label} | checks={v.get('checks')}")


if __name__ == "__main__":
    main()
