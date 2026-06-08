"""Liquidez diária e sweeps — Aulas OED 019, 035 e 053."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from enum import Enum
from typing import Mapping

import pandas as pd

Candle = Mapping[str, float]


class SweepType(str, Enum):
    PDH = "PDH_SWEEP"
    PDL = "PDL_SWEEP"


@dataclass(frozen=True)
class DailyLiquidity:
    session_date: date
    pdh: float
    pdl: float

    @property
    def range(self) -> float:
        return self.pdh - self.pdl


def _bar_date(ts: int) -> date:
    return datetime.fromtimestamp(int(ts), tz=timezone.utc).replace(tzinfo=None).date()


def daily_levels_from_d1(
    df_d1: pd.DataFrame,
    session_date: date,
) -> DailyLiquidity | None:
    """PDH/PDL do ultimo dia D1 fechado antes de session_date (sem look-ahead)."""
    if df_d1.empty or "time" not in df_d1.columns:
        return None

    dates = sorted({_bar_date(int(t)) for t in df_d1["time"].unique()})
    prev_dates = [d for d in dates if d < session_date]
    if not prev_dates:
        return None

    prev = prev_dates[-1]
    day = df_d1[df_d1["time"].map(lambda t: _bar_date(int(t))) == prev]
    if day.empty:
        return None

    return DailyLiquidity(
        session_date=prev,
        pdh=float(day["high"].max()),
        pdl=float(day["low"].min()),
    )


def calc_previous_day_levels(
    df: pd.DataFrame,
    session_date: date,
) -> DailyLiquidity | None:
    """PDH/PDL do dia anterior ao session_date (calendário UTC do bar)."""
    if df.empty or "time" not in df.columns:
        return None

    work = df[["time", "high", "low"]].copy()
    work["session_date"] = work["time"].map(_bar_date)

    prev_dates = sorted(d for d in work["session_date"].unique() if d < session_date)
    if not prev_dates:
        return None

    prev = prev_dates[-1]
    day = work.loc[work["session_date"] == prev]
    if day.empty:
        return None

    return DailyLiquidity(
        session_date=prev,
        pdh=float(day["high"].max()),
        pdl=float(day["low"].min()),
    )


def checar_liquidity_sweep(
    candle_atual: Candle,
    pdh: float,
    pdl: float,
    *,
    strict_close: bool = True,
) -> SweepType | None:
    """Detecta sweep de PDH/PDL sem aceitação pelo corpo (Aula 019, 035).

    Sweep de alta: pavio fura PDH, close não sustenta acima.
    Sweep de baixa: pavio fura PDL, close não sustenta abaixo.
    """
    high = float(candle_atual["high"])
    low = float(candle_atual["low"])
    close = float(candle_atual["close"])

    if high > pdh and (close <= pdh if strict_close else True):
        return SweepType.PDH

    if low < pdl and (close >= pdl if strict_close else True):
        return SweepType.PDL

    return None


def find_sweeps(
    df: pd.DataFrame,
    *,
    strict_close: bool = True,
) -> list[tuple[int, SweepType, DailyLiquidity]]:
    """Varre histórico M15 e lista sweeps diários detectados."""
    if df.empty:
        return []

    required = {"time", "high", "low", "close"}
    if not required.issubset(df.columns):
        raise ValueError(f"DataFrame precisa das colunas {required}")

    hits: list[tuple[int, SweepType, DailyLiquidity]] = []
    rows = df.to_dict("records")

    for i, row in enumerate(rows):
        session_date = _bar_date(row["time"])
        levels = calc_previous_day_levels(df.iloc[: i + 1], session_date)
        if levels is None:
            continue

        sweep = checar_liquidity_sweep(row, levels.pdh, levels.pdl, strict_close=strict_close)
        if sweep is not None:
            hits.append((i, sweep, levels))

    return hits
