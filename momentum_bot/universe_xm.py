"""Universo XM — core + scan dinamico de liquidez MT5."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCAN_CACHE = ROOT / "data" / "xm" / "universe_scan.json"

DEFAULT_BENCHMARK = "US30Cash"

# Simbolos core validados na XM (evita nomes que falham no copy_rates_range)
CORE_SYMBOLS: list[str] = [
    "EURUSD",
    "GBPUSD",
    "AUDUSD",
    "USDJPY",
    "USDCAD",
    "USDCHF",
    "NZDUSD",
    "GOLD",
    "US30Cash",
    "EU50Cash",
    "BRENTCash",
    "BTCUSD",
    "ETHUSD",
]


def load_scan_cache(path: Path = SCAN_CACHE) -> dict | None:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def scanned_symbols(*, max_total: int | None = None) -> list[str]:
    """Universo do ultimo scan de liquidez (discover_xm.py)."""
    cached = load_scan_cache()
    if not cached or not cached.get("symbols"):
        return list(CORE_SYMBOLS)
    syms = list(cached["symbols"])
    if max_total:
        syms = syms[:max_total]
    return syms


def broad_symbols(*, max_total: int = 120) -> list[str]:
    """Core + scan, deduplicado; core sempre presente."""
    seen: set[str] = set()
    out: list[str] = []
    for s in CORE_SYMBOLS:
        if s not in seen:
            seen.add(s)
            out.append(s)
    for s in scanned_symbols():
        if s not in seen:
            seen.add(s)
            out.append(s)
    return out[:max_total] if max_total else out


def legacy_basic_symbols() -> list[str]:
    """Universo minimo original (11 simbolos)."""
    return [
        "EURUSD",
        "GBPUSD",
        "AUDUSD",
        "USDJPY",
        "USDCAD",
        "USDCHF",
        "NZDUSD",
        "GOLD",
        "US30Cash",
        "BTCUSD",
        "ETHUSD",
    ]


def all_symbols(profile: str = "broad") -> list[str]:
    if profile == "basic":
        return legacy_basic_symbols()
    return broad_symbols()
