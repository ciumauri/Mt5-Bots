"""Carrega funções do curso DHI (examples/7. functions.py)."""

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
    spec = importlib.util.spec_from_file_location("dhi_functions", _FUNCTIONS_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"Não encontrado: {_FUNCTIONS_PATH}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    _cached = mod
    return mod
