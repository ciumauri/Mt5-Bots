"""Carrega funções do curso DHI ou fallback yfinance nativo."""

from __future__ import annotations

import importlib.util
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_FUNCTIONS_PATH = _ROOT / "examples" / "7. functions.py"

_cached = None


def load_course_functions():
    global _cached
    if _cached is not None:
        return _cached

    if _FUNCTIONS_PATH.is_file():
        spec = importlib.util.spec_from_file_location("dhi_functions", _FUNCTIONS_PATH)
        if spec is not None and spec.loader is not None:
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _cached = mod
            return mod

    from momentum_bot import providers

    print("[dhi] examples/7. functions.py ausente — usando provider yfinance nativo")
    _cached = providers
    return providers
