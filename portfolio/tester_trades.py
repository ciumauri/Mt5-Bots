"""Extrai trades fechados do StrategyTester para a engine de validacao."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

_DEAL_ENTRY_OUT = 1


def trades_df_from_tester(tester, *, deposit: float | None = None) -> pd.DataFrame:
    """DataFrame padrao: date, pnl_usd, pnl_percent (fracao do saldo antes do trade)."""
    initial = float(deposit or tester.tester_config["deposit"])
    rows: list[dict] = []

    for deal in tester.simulated_mt5.DEALS:
        if getattr(deal, "entry", None) != _DEAL_ENTRY_OUT:
            continue

        profit = float(deal.profit) + float(getattr(deal, "commission", 0) or 0)
        balance_after = getattr(deal, "balance", None)
        if balance_after is not None:
            balance_before = float(balance_after) - profit
        else:
            balance_before = initial

        pnl_pct = profit / balance_before if balance_before > 0 else 0.0
        ts = int(deal.time)
        rows.append(
            {
                "date": pd.to_datetime(ts, unit="s", utc=True).tz_convert(None),
                "pnl_usd": profit,
                "pnl_percent": pnl_pct,
                "symbol": getattr(deal, "symbol", ""),
                "magic": getattr(deal, "magic", 0),
            }
        )

    if not rows:
        return pd.DataFrame(columns=["date", "pnl_usd", "pnl_percent", "symbol", "magic"])

    df = pd.DataFrame(rows).sort_values("date").reset_index(drop=True)
    return df


def export_trades_csv(df: pd.DataFrame, slug: str, output_dir: str | Path = "ValidationExports") -> Path:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{slug}.csv"
    export = df[["date", "pnl_percent"]].copy()
    export["date"] = pd.to_datetime(export["date"]).dt.strftime("%Y-%m-%d")
    export.to_csv(path, index=False)
    return path
