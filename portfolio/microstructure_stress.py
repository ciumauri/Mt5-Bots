"""Cap. 10 DQ Labs — stress de microestrutura (slippage/spread) sobre trades IS.

Aplica custo fixo por trade ao CSV exportado e reavalia o veredito.

  ./run.sh portfolio/microstructure_stress.py
  ./run.sh portfolio/microstructure_stress.py --slippage-bps 10 --only orb_us30
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd

from portfolio.promotion_criteria import FLEET
from portfolio.validation_engine import PortfolioValidationEngine, ValidationCriteria

DEPOSIT = 10_000.0


def stress_slug(
    validation_dir: Path,
    slug: str,
    *,
    slippage_bps: float,
    deposit: float = DEPOSIT,
    criteria: ValidationCriteria | None = None,
) -> dict | None:
    path = validation_dir / f"{slug}_is2025.csv"
    if not path.exists():
        return None

    cost = slippage_bps / 10_000.0
    df = pd.read_csv(path, parse_dates=["date"])
    if df.empty:
        return None

    base = PortfolioValidationEngine(df, deposit=deposit)
    base_verdict = base.veredito(criteria)

    stressed = df.copy()
    stressed["pnl_percent"] = stressed["pnl_percent"] - cost
    stressed_engine = PortfolioValidationEngine(stressed, deposit=deposit)
    stressed_verdict = stressed_engine.veredito(criteria)

    return {
        "slug": slug,
        "trades": len(df),
        "slippage_bps": slippage_bps,
        "base_return_pct": base.analisar_estagnacao_e_metricas().get("total_return_percent", 0.0),
        "stressed_return_pct": stressed_engine.analisar_estagnacao_e_metricas().get(
            "total_return_percent", 0.0
        ),
        "base_approved": base_verdict.get("aprovada"),
        "stressed_approved": stressed_verdict.get("aprovada"),
        "base_fr": base.analisar_estagnacao_e_metricas().get("fator_recuperacao", 0.0),
        "stressed_fr": stressed_engine.analisar_estagnacao_e_metricas().get("fator_recuperacao", 0.0),
    }


def print_stress(results: list[dict], slippage_bps: float) -> None:
    print("\n" + "=" * 72)
    print(f"MICROESTRUTURA — STRESS SLIPPAGE {slippage_bps:.0f} bps/trade (Cap.10)")
    print("=" * 72)
    print(f"{'Bot':<18} {'Trades':<7} {'Ret base':<10} {'Ret stress':<11} {'FR base':<8} {'FR stress':<9} Veredito")
    print("-" * 72)

    for r in results:
        base_v = "OK" if r["base_approved"] is True else ("—" if r["base_approved"] is None else "FAIL")
        stress_v = "OK" if r["stressed_approved"] is True else ("—" if r["stressed_approved"] is None else "FAIL")
        delta = "mantem" if r["base_approved"] == r["stressed_approved"] else "DEGRADA"
        print(
            f"{r['slug']:<18} {r['trades']:<7} "
            f"{r['base_return_pct']:>+8.2f}% {r['stressed_return_pct']:>+9.2f}% "
            f"{r['base_fr']:>7.2f} {r['stressed_fr']:>8.2f}  {base_v}->{stress_v} ({delta})"
        )

    degraded = [r["slug"] for r in results if r["base_approved"] is True and r["stressed_approved"] is False]
    if degraded:
        print(f"\n[ALERTA] Slippage reprova no stress: {', '.join(degraded)}")
    else:
        print("\n[NORMAL] Nenhum bot aprovado degradou com o custo simulado.")


def main() -> None:
    p = argparse.ArgumentParser(description="Stress microestrutura Cap.10")
    p.add_argument("--validation-dir", default="ValidationExports")
    p.add_argument("--slippage-bps", type=float, default=5.0, help="Custo por trade em bps do saldo")
    p.add_argument("--only", choices=list(FLEET.keys()))
    args = p.parse_args()

    val_dir = ROOT / args.validation_dir
    slugs = [args.only] if args.only else list(FLEET.keys())

    results = []
    for slug in slugs:
        r = stress_slug(val_dir, slug, slippage_bps=args.slippage_bps)
        if r:
            results.append(r)

    if not results:
        print(f"Sem CSVs IS em {val_dir}/ — rode validate_portfolio.py --wfa")
        return

    print_stress(results, args.slippage_bps)


if __name__ == "__main__":
    main()
