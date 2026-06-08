"""Fair Value Gap (FVG) + Displacement — Aulas OED 030, 031 e 066."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Mapping, Sequence

import pandas as pd

Candle = Mapping[str, float]


class FVGSide(str, Enum):
    BULL = "BULLISH"
    BEAR = "BEARISH"


@dataclass(frozen=True)
class FairValueGap:
    side: FVGSide
    top: float
    bottom: float
    entrada_proximal: float
    displacement: float
    bar_index: int | None = None
    time: int | None = None

    @property
    def mid(self) -> float:
        return (self.top + self.bottom) / 2

    @property
    def size(self) -> float:
        return self.top - self.bottom

    def as_dict(self) -> dict:
        """Formato legado compatível com mapear_fvg_m15."""
        out: dict = {
            "tipo": self.side.value,
            "entrada_proximal": self.entrada_proximal,
            "displacement": self.displacement,
        }
        if self.side == FVGSide.BULL:
            out["fundo_fvg"] = self.bottom
            out["topo_fvg"] = self.top
        else:
            out["topo_fvg"] = self.top
            out["fundo_fvg"] = self.bottom
        return out


def _candle_body(c: Candle) -> float:
    return abs(float(c["close"]) - float(c["open"]))


def _candle_range(c: Candle) -> float:
    return float(c["high"]) - float(c["low"])


def _passes_displacement(
    c2: Candle,
    *,
    min_body_ratio: float,
    min_body_points: float,
) -> bool:
    body = _candle_body(c2)
    rng = _candle_range(c2)
    if rng <= 0:
        return False
    if body < min_body_points:
        return False
    return body / rng >= min_body_ratio


def mapear_fvg_m15(
    candles: Sequence[Candle],
    *,
    min_body_ratio: float = 0.6,
    min_body_points: float = 0.0,
    min_gap_points: float = 0.0,
    require_displacement: bool = True,
) -> dict | None:
    """Analisa 3 candles M15 buscando FVG com displacement (Aula 030-031, 066).

    candles: index 0=antigo, 1=displacement, 2=atual/confirmação.
    """
    if len(candles) < 3:
        return None

    c1, c2, c3 = candles[0], candles[1], candles[2]
    if require_displacement and not _passes_displacement(
        c2, min_body_ratio=min_body_ratio, min_body_points=min_body_points
    ):
        return None

    h1, l1 = float(c1["high"]), float(c1["low"])
    h3, l3 = float(c3["high"]), float(c3["low"])
    displacement = _candle_body(c2)

    # Bullish FVG: low do candle 3 acima do high do candle 1
    if l3 > h1:
        if l3 - h1 < min_gap_points:
            return None
        gap = FairValueGap(
            side=FVGSide.BULL,
            bottom=h1,
            top=l3,
            entrada_proximal=l3,
            displacement=displacement,
        )
        return gap.as_dict()

    # Bearish FVG: high do candle 3 abaixo do low do candle 1
    if h3 < l1:
        if l1 - h3 < min_gap_points:
            return None
        gap = FairValueGap(
            side=FVGSide.BEAR,
            bottom=h3,
            top=l1,
            entrada_proximal=h3,
            displacement=displacement,
        )
        return gap.as_dict()

    return None


def detect_fvgs(
    df: pd.DataFrame,
    *,
    min_body_ratio: float = 0.6,
    min_body_points: float = 0.0,
    min_gap_points: float = 0.0,
    require_displacement: bool = True,
) -> list[FairValueGap]:
    """Varre OHLC e retorna todos os FVGs confirmados no histórico."""
    if len(df) < 3:
        return []

    required = {"time", "open", "high", "low", "close"}
    if not required.issubset(df.columns):
        raise ValueError(f"DataFrame precisa das colunas {required}")

    gaps: list[FairValueGap] = []
    rows = df.to_dict("records")

    for i in range(2, len(rows)):
        window = rows[i - 2 : i + 1]
        raw = mapear_fvg_m15(
            window,
            min_body_ratio=min_body_ratio,
            min_body_points=min_body_points,
            require_displacement=require_displacement,
        )
        if raw is None:
            continue

        size = raw["topo_fvg"] - raw["fundo_fvg"]
        if size < min_gap_points:
            continue

        side = FVGSide.BULL if raw["tipo"] == "BULLISH" else FVGSide.BEAR
        gaps.append(
            FairValueGap(
                side=side,
                top=raw["topo_fvg"],
                bottom=raw["fundo_fvg"],
                entrada_proximal=raw["entrada_proximal"],
                displacement=raw["displacement"],
                bar_index=i,
                time=int(rows[i]["time"]),
            )
        )

    return gaps
