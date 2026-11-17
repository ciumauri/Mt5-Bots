"""Datas de rebalance — sem dependência de pandas_market_calendars."""

from __future__ import annotations

import pandas as pd


def _next_business_day(ts: pd.Timestamp) -> str:
    nxt = ts + pd.Timedelta(days=1)
    while nxt.weekday() >= 5:
        nxt += pd.Timedelta(days=1)
    return nxt.strftime("%Y-%m-%d")


def _naive(ts: pd.Timestamp) -> pd.Timestamp:
    """pd.Timestamp.utcnow() vem com fuso; o fim de trimestre é ingênuo."""
    ts = pd.Timestamp(ts)
    if ts.tzinfo is not None:
        ts = ts.tz_convert("UTC").tz_localize(None)
    return ts


def _quarter_end_after(ts: pd.Timestamp) -> pd.Timestamp:
    ts = _naive(ts)
    for year in range(ts.year, ts.year + 2):
        for month in (3, 6, 9, 12):
            candidate = pd.Timestamp(year=year, month=month, day=1) + pd.offsets.MonthEnd(0)
            if candidate >= ts:
                return candidate
    return ts + pd.offsets.QuarterEnd(0)


def suggested_rebalance(signal_date: pd.Timestamp, holding_months: int = 3) -> tuple[str, str]:
    """Data sugerida e nota (mensal ou trimestral)."""
    signal_date = _naive(signal_date)
    if holding_months <= 1:
        return _next_business_day(signal_date), "mensal - 1o dia util apos fechamento do mes"

    q_end = _quarter_end_after(signal_date)
    if signal_date >= q_end - pd.Timedelta(days=5) and signal_date.month in (3, 6, 9, 12):
        return _next_business_day(signal_date), f"trimestral - apos fechamento {q_end.strftime('%Y-%m')}"

    return (
        _next_business_day(q_end),
        f"trimestral - aguardar fechamento {q_end.strftime('%Y-%m')} (holding={holding_months}m)",
    )


def next_rebalance_after(last_rebalance_date: str, holding_months: int = 3) -> tuple[str, str]:
    """Próximo rebalance após um ultimo_rb já executado no broker."""
    last = pd.Timestamp(last_rebalance_date)
    if holding_months <= 1:
        nxt = last + pd.offsets.MonthBegin(1)
        return _next_business_day(nxt - pd.Timedelta(days=1)), "mensal (+1m)"

    due = last + pd.DateOffset(months=holding_months)
    return due.strftime("%Y-%m-%d"), f"trimestral (+{holding_months}m)"
