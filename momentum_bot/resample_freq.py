"""Frequências de resample compatíveis com pandas antigo (Wine) e novo."""

from __future__ import annotations

import pandas as pd


def month_end_freq() -> str:
    """ME (pandas ≥2.2) ou M (pandas legado no Wine Python)."""
    try:
        pd.tseries.frequencies.to_offset("ME")
        return "ME"
    except (ValueError, KeyError):
        return "M"
