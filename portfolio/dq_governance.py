"""Cap. 10 DQ — painel unificado de governanca do portfólio.

  ./run.sh portfolio/dq_governance.py                 # tiers + journal offline
  ./run.sh portfolio/dq_governance.py --sync-journal  # atualiza journal MT5 antes
  ./run.sh portfolio/dq_governance.py --grids         # inclui registry de grids

Le ValidationExports/ e Reports/forward_journal.csv (gerados pelos runners).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from portfolio.promotion_criteria import TIER_FULL, TIER_LAB, TIER_MONITOR, evaluate_fleet


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Governanca DQ Cap.10 — tiers de promocao")
    p.add_argument("--sync-journal", action="store_true", help="Sync MT5 -> forward_journal.csv")
    p.add_argument("--grids", action="store_true", help="Roda grid_registry --list")
    p.add_argument("--stress-bps", type=float, default=None, help="Stress microestrutura (bps/trade)")
    p.add_argument("--validation-dir", default="ValidationExports")
    return p.parse_args()


def _print_tiers(promotions) -> None:
    print("\n" + "=" * 72)
    print("GOVERNANCA DE PORTFOLIO — TIERS DE PROMOCAO (Cap.10)")
    print("=" * 72)
    print(f"{'Bot':<18} {'Tier':<8} {'Risco':<6} {'IS':<14} {'OOS':<14} {'Fwd':<12} Motivo")
    print("-" * 72)

    agg_risk = 0.0
    for p in promotions:
        fwd = f"{p.forward_trades}t {p.forward_net:+.0f}" if p.forward_trades else "—"
        motivo = " | ".join(p.reasons[:2]) if p.reasons else ""
        print(
            f"{p.slug:<18} {p.tier:<8} {p.risk_pct:.1f}%  "
            f"{p.is_verdict:<14} {p.oos_verdict:<14} {fwd:<12} {motivo}"
        )
        if p.tier in (TIER_FULL, TIER_MONITOR):
            agg_risk += p.risk_pct

    print("-" * 72)
    print(f"Risco agregado (FULL+MONITOR): ~{agg_risk:.1f}% stops simultaneos")
    print()
    print("Tiers:")
    print(f"  {TIER_FULL}     — lab IS+OOS ok; elegivel capital pleno locked")
    print(f"  {TIER_MONITOR} — demo forward / risco reduzido / microestrutura")
    print(f"  {TIER_LAB}     — so laboratorio; nao alocar capital real")


def _print_forward_summary() -> None:
    path = ROOT / "Reports" / "forward_journal.csv"
    if not path.exists():
        print("\n[Cap.09] Sem forward_journal.csv — rode: ./run.sh portfolio/forward_journal.py")
        return
    import pandas as pd

    df = pd.read_csv(path)
    df = df[df["bot"] != "probe"]
    if df.empty:
        print("\n[Cap.09] Journal vazio (sem trades de bots).")
        return
    print(f"\n[Cap.09] Forward journal: {len(df)} trades | net={df['profit'].sum():+.2f}")
    for bot, g in df.groupby("bot"):
        exits = g["exit_type"].value_counts().to_dict()
        ex = ", ".join(f"{k}={v}" for k, v in exits.items())
        print(f"  {bot}: {len(g)} trades net={g['profit'].sum():+.2f} [{ex}]")


def main() -> None:
    args = _parse_args()

    if args.sync_journal:
        from portfolio.forward_journal import sync_journal, _print_summary

        rows = sync_journal(30)
        _print_summary(rows)

    if args.grids:
        from portfolio.grid_registry import run as grid_run

        grid_run(list_only=True, copy=False)

    val_dir = ROOT / args.validation_dir
    if not val_dir.exists() or not list(val_dir.glob("*.csv")):
        print(f"\n[Cap.08] Sem CSVs em {val_dir}/ — rode validate_portfolio.py --wfa")

    promotions = evaluate_fleet(
        validation_dir=val_dir,
        journal_path=ROOT / "Reports" / "forward_journal.csv",
    )
    _print_tiers(promotions)
    _print_forward_summary()

    from portfolio.forward_adherence import evaluate_adherence, print_adherence

    adherence = evaluate_adherence(
        validation_dir=val_dir,
        journal_path=ROOT / "Reports" / "forward_journal.csv",
    )
    print_adherence(adherence)

    from portfolio.portfolio_fit import evaluate_portfolio_fit, print_portfolio_fit

    fit = evaluate_portfolio_fit(
        validation_dir=val_dir,
        journal_path=ROOT / "Reports" / "forward_journal.csv",
    )
    print_portfolio_fit(fit)

    if args.stress_bps is not None:
        from portfolio.microstructure_stress import print_stress, stress_slug
        from portfolio.promotion_criteria import FLEET

        stress_results = [
            r
            for slug in FLEET
            if (r := stress_slug(val_dir, slug, slippage_bps=args.stress_bps))
        ]
        if stress_results:
            print_stress(stress_results, args.stress_bps)


if __name__ == "__main__":
    main()
