"""Cap. 04–06 DQ — registry central de grids + analise de vizinhanca.

Indexa CSVs de grid search em Reports/ e Reports/grids/, roda plateau check.

  ./run.sh portfolio/grid_registry.py              # indexa + analisa todos
  ./run.sh portfolio/grid_registry.py --list       # so lista arquivos
  ./run.sh portfolio/grid_registry.py --only smc   # filtra por slug
"""

from __future__ import annotations

import argparse
import csv
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd

from portfolio.validation_engine import PortfolioValidationEngine

REPORTS = ROOT / "Reports"
GRIDS_DIR = REPORTS / "grids"
INDEX_CSV = GRIDS_DIR / "_index.csv"

# slug -> (param_col, metric_col, filtro IS apenas)
GRID_SPECS: dict[str, tuple[str, str]] = {
    "smc": ("min_body_ratio", "net_profit"),
    "orb": ("payoff_rr", "net_profit"),
    "didi": ("compression_pips", "net_profit"),
    "breakout": ("window", "net_profit"),
}

SOURCE_GLOBS = (
    "grid_search_*.csv",
    "grids/*.csv",
)


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Registry DQ Cap.04-06 — grids + vizinhanca")
    p.add_argument("--list", action="store_true", help="So lista CSVs indexados")
    p.add_argument("--only", help="Filtra slug (smc, orb, didi, breakout)")
    p.add_argument("--no-copy", action="store_true", help="Nao copia para Reports/grids/")
    return p.parse_args()


def _slug_from_name(name: str) -> str:
    n = name.lower().replace("grid_search_", "").replace(".csv", "")
    for key in GRID_SPECS:
        if key in n:
            return key
    return n.split("_")[0] if "_" in n else n


def discover_grid_csvs() -> list[Path]:
    found: dict[str, Path] = {}
    for pattern in SOURCE_GLOBS:
        for path in REPORTS.glob(pattern):
            if path.name.startswith("_"):
                continue
            key = str(path.resolve())
            if key not in found or "grids" not in str(found[key]):
                found[key] = path
    return sorted(found.values(), key=lambda p: p.stat().st_mtime, reverse=True)


def register_grid(source: Path, *, copy: bool = True) -> Path:
    """Copia grid para Reports/grids/{nome} e retorna destino."""
    GRIDS_DIR.mkdir(parents=True, exist_ok=True)
    dest = GRIDS_DIR / source.name
    if copy and source.resolve() != dest.resolve():
        shutil.copy2(source, dest)
    return dest if dest.exists() else source


def build_index(csv_paths: list[Path]) -> pd.DataFrame:
    rows = []
    for path in csv_paths:
        try:
            df = pd.read_csv(path)
        except Exception as exc:
            rows.append({"file": path.name, "slug": _slug_from_name(path.name), "rows": 0, "error": str(exc)})
            continue
        slug = _slug_from_name(path.name)
        is_rows = df[df["period"].eq("IS2025")] if "period" in df.columns else df
        best_net = float(is_rows["net_profit"].max()) if "net_profit" in is_rows.columns and len(is_rows) else 0.0
        rows.append(
            {
                "file": path.name,
                "slug": slug,
                "rows": len(df),
                "is_rows": len(is_rows),
                "best_net": best_net,
                "modified": path.stat().st_mtime,
                "error": "",
            }
        )
    return pd.DataFrame(rows)


def analyze_neighborhood(path: Path) -> dict | None:
    slug = _slug_from_name(path.name)
    spec = GRID_SPECS.get(slug)
    if spec is None:
        return None

    param_col, metric_col = spec
    df = pd.read_csv(path)
    if "period" in df.columns:
        df = df[df["period"].eq("IS2025") | ~df["period"].isin(["OOS2026", "OOS"])]
    if param_col not in df.columns or metric_col not in df.columns:
        return None

    best_idx = int(df[metric_col].idxmax())
    best_val = float(df.loc[best_idx, param_col])
    return PortfolioValidationEngine.analisar_vizinhanca_parametro(
        df, param_col, metric_col=metric_col, best_value=best_val
    )


def run(*, list_only: bool = False, only: str | None = None, copy: bool = True) -> None:
    sources = discover_grid_csvs()
    if not sources:
        print(f"Nenhum grid CSV em {REPORTS}/ (rode *\_bot/grid_search.py primeiro).")
        return

    registered: list[Path] = []
    for src in sources:
        slug = _slug_from_name(src.name)
        if only and only not in slug:
            continue
        dest = register_grid(src, copy=copy)
        registered.append(dest)

    index = build_index(registered)
    GRIDS_DIR.mkdir(parents=True, exist_ok=True)
    index.to_csv(INDEX_CSV, index=False)

    print(f"\n=== GRID REGISTRY (Cap.04) — {len(registered)} arquivo(s) ===")
    print(f"Indice: {INDEX_CSV}\n")
    for _, row in index.iterrows():
        flag = f" ERRO={row['error']}" if row.get("error") else ""
        print(f"  [{row['slug']}] {row['file']} rows={row['rows']} best_net={row.get('best_net', 0):+.2f}{flag}")

    if list_only:
        return

    print("\n=== VIZINHANCA DE PARAMETRO (Cap.05-06) ===")
    seen_slug: set[str] = set()
    for path in registered:
        slug = _slug_from_name(path.name)
        if slug in seen_slug:
            continue
        seen_slug.add(slug)
        result = analyze_neighborhood(path)
        if result is None:
            print(f"\n  [{slug}] spec/param col ausente — pulado")
            continue
        status = "ROBUSTO (regiao plana)" if result["robusto"] else "FRAGIL (pico isolado?)"
        print(f"\n  [{slug}] param={result['parametro']} best={result['melhor_valor']}")
        print(f"    metrica={result['melhor_metrica']:.2f} min_viz={result['min_vizinhanca']:.2f} plateau={result['plateau_ratio']:.2f}")
        print(f"    => {status}")


def main() -> None:
    args = _parse_args()
    run(list_only=args.list, only=args.only, copy=not args.no_copy)


if __name__ == "__main__":
    main()
