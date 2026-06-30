"""Backtest simples equal-weight com shift(1) (NB2)."""

from __future__ import annotations

import pandas as pd

from momentum_bot import config


def calculate_monthly_strategy_return(
    etf_list: list[str],
    date: pd.Timestamp,
    df_returns: pd.DataFrame,
    return_cap: float = config.RETURN_CAP,
) -> float:
    if date not in df_returns.index:
        return 0.0

    available: list[float] = []
    for etf in etf_list:
        if etf not in df_returns.columns:
            continue
        val = df_returns.loc[date, etf]
        if pd.notna(val):
            capped = max(min(float(val), return_cap), -return_cap)
            available.append(capped)

    return sum(available) / len(available) if available else 0.0


def backtest_momentum_simple(
    top_etfs: pd.Series,
    df_returns: pd.DataFrame,
    spy_returns: pd.Series,
    *,
    start_date: str | None = None,
) -> pd.DataFrame:
    if start_date is None:
        start = max(top_etfs.index.min(), df_returns.index.min())
    else:
        start = pd.to_datetime(start_date)

    picks = top_etfs[top_etfs.index >= start].copy()
    rets = df_returns[df_returns.index >= start].copy()
    spy = spy_returns[spy_returns.index >= start].copy()

    shifted = picks.shift(1).dropna()
    strategy_index = 100.0
    spy_index = 100.0
    rows: list[dict] = []

    for date in shifted.index:
        etfs = shifted.loc[date]
        strat_ret = calculate_monthly_strategy_return(etfs, date, rets)
        spy_ret = float(spy.loc[date]) if date in spy.index and pd.notna(spy.loc[date]) else 0.0

        strategy_index *= 1.0 + strat_ret
        spy_index *= 1.0 + spy_ret

        rows.append(
            {
                "Month": date,
                "Top_ETFs_Held": etfs,
                "Strategy_Return": strat_ret,
                "SPY_Return": spy_ret,
                "Strategy_Index": strategy_index,
                "SPY_Index": spy_index,
                "Cumulative_Alpha": strategy_index - spy_index,
            }
        )

    return pd.DataFrame(rows).set_index("Month")


def print_summary(results: pd.DataFrame) -> None:
    if results.empty:
        print("Backtest simples vazio.")
        return

    final_strat = results["Strategy_Index"].iloc[-1]
    final_spy = results["SPY_Index"].iloc[-1]
    print(f"Período: {results.index[0].date()} → {results.index[-1].date()} ({len(results)} meses)")
    print(f"Strategy total: {((final_strat / 100) - 1) * 100:.2f}%")
    print(f"SPY total:      {((final_spy / 100) - 1) * 100:.2f}%")
    print(f"Alpha (índice): {final_strat - final_spy:.2f} pts")
