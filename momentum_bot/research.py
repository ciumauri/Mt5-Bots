"""NB1 — validação momentum (deciles, cobertura)."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from momentum_bot import config
from momentum_bot.data import (
    ensure_data_dir,
    fetch_monthly_prices,
    filter_universe_by_coverage,
    monthly_returns,
)


def decile_analysis(df_monthly: pd.DataFrame, lookbacks: tuple[int, ...]) -> pd.DataFrame:
    rows: list[dict] = []
    for lb in lookbacks:
        trailing = df_monthly.pct_change(lb)
        for date, row in trailing.dropna(how="all").iterrows():
            valid = row.dropna()
            if len(valid) < 10:
                continue
            ranks = valid.rank(ascending=False)
            deciles = pd.qcut(ranks, 10, labels=False, duplicates="drop") + 1
            for d in range(1, int(deciles.max()) + 1):
                mask = deciles == d
                rows.append(
                    {
                        "date": date,
                        "lookback": lb,
                        "decile": d,
                        "mean_return": valid[mask].mean(),
                    }
                )
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    summary = out.groupby(["lookback", "decile"])["mean_return"].mean().reset_index()
    return summary


def plot_decile_heatmap(summary: pd.DataFrame, path: Path) -> None:
    if summary.empty:
        return
    pivot = summary.pivot(index="decile", columns="lookback", values="mean_return")
    pivot = pivot.sort_index(ascending=False)
    fig, ax = plt.subplots(figsize=(10, 6))
    sns.heatmap(pivot.mul(100).round(2), annot=True, fmt=".2f", cmap="RdYlGn", ax=ax)
    ax.set_title("Momentum deciles — retorno médio (%)")
    ax.set_xlabel("Lookback (meses)")
    ax.set_ylabel("Decil (10 = melhor momentum)")
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


def run_research(*, refresh: bool = False, source: str | None = None) -> None:
    ensure_data_dir()
    if refresh or not config.PKL_MONTHLY.exists():
        print("[research] baixando preços mensais...")
        raw = fetch_monthly_prices(source=source)
    else:
        raw = pd.read_pickle(config.PKL_MONTHLY)

    filtered, cutoff = filter_universe_by_coverage(raw)
    print(f"[research] corte cobertura: {cutoff.date()} | ETFs: {filtered.shape[1]}")

    summary = decile_analysis(filtered, config.DECILE_LOOKBACKS)
    csv_path = config.REPORTS_DIR / "momentum_deciles.csv"
    summary.to_csv(csv_path, index=False)
    print(f"[research] salvo {csv_path}")

    heatmap_path = config.REPORTS_DIR / "momentum_deciles_heatmap.png"
    plot_decile_heatmap(summary, heatmap_path)
    print(f"[research] salvo {heatmap_path}")

    if not summary.empty:
        for lb in config.DECILE_LOOKBACKS:
            sub = summary[summary["lookback"] == lb]
            if sub.empty:
                continue
            top = sub[sub["decile"] == sub["decile"].max()]["mean_return"].iloc[0]
            bot = sub[sub["decile"] == sub["decile"].min()]["mean_return"].iloc[0]
            print(f"  lookback {lb}m: decil top {top*100:.2f}% vs bottom {bot*100:.2f}%")


def main() -> None:
    parser = argparse.ArgumentParser(description="NB1 — validação momentum (deciles)")
    parser.add_argument("--refresh", action="store_true", help="re-baixa preços")
    parser.add_argument("--source", default=None, help="yf | FMP | EOD")
    args = parser.parse_args()
    run_research(refresh=args.refresh, source=args.source)


if __name__ == "__main__":
    main()
