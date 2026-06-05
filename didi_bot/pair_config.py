"""Configuracao por par (live / portfolio)."""

from dataclasses import dataclass
from types import ModuleType


@dataclass(frozen=True)
class PairConfig:
    symbol: str
    magic_number: int
    risk_percent: float
    slippage: int = 100
    max_positions: int = 1
    label: str = ""


def from_profile(profile: ModuleType, risk_percent: float | None = None) -> PairConfig:
    symbol = profile.SYMBOLS[0]
    risk = risk_percent if risk_percent is not None else profile.RISK_PERCENT
    return PairConfig(
        symbol=symbol,
        magic_number=profile.MAGIC_NUMBER,
        risk_percent=risk,
        slippage=profile.SLIPPAGE,
        max_positions=profile.MAX_TOTAL_POSITIONS,
        label=getattr(profile, "BOT_VERSION", symbol),
    )
