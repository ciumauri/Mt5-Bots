"""Redireciona para live_portfolio.py unificado (3 snipers)."""

import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parent.parent / "live_portfolio.py"), run_name="__main__")
