"""Relatórios e gráficos."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from momentum_bot import config
from momentum_bot.dhi import load_course_functions


def plot_equity_curve(
    report: pd.DataFrame,
    *,
    path: Path | None = None,
    title: str = "Momentum vs SPY",
) -> Path:
    config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out = path or config.REPORTS_DIR / "momentum_equity_curve.png"

    fig, ax = plt.subplots(figsize=(12, 6))
    if "Portfolio Cumulative Return" in report.columns:
        ax.plot(report.index, report["Portfolio Cumulative Return"], label="Momentum")
    if "SPY Cumulative Return" in report.columns:
        ax.plot(report.index, report["SPY Cumulative Return"], label="SPY")
    ax.set_title(title)
    ax.set_ylabel("Cumulative return (base 1)")
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=120)
    plt.close(fig)
    return out


def plot_simple_equity(results: pd.DataFrame, path: Path | None = None) -> Path:
    config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out = path or config.REPORTS_DIR / "momentum_simple_equity.png"

    fig, ax = plt.subplots(figsize=(12, 6))
    ax.plot(results.index, results["Strategy_Index"], label="Strategy")
    ax.plot(results.index, results["SPY_Index"], label="SPY")
    ax.set_title("Backtest simples — Momentum vs SPY")
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=120)
    plt.close(fig)
    return out


def build_tear_sheet(report: pd.DataFrame, *, start_date: str, end_date: str) -> pd.DataFrame:
    fn = load_course_functions()
    rets = report[["Portfolio Monthly Return"]].rename(
        columns={"Portfolio Monthly Return": "Strategy_Return"}
    )
    if "SPY Monthly Return" in report.columns:
        rets["SPY_Return"] = report["SPY Monthly Return"]
    return fn.tear_sheet(
        rets,
        start_date,
        end_date,
        exchange=config.EXCHANGE,
        frequency="M",
        benchmark_col="SPY_Return",
    )
