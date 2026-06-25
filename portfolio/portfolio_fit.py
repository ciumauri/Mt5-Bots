"""Cap. 08 DQ — portfolio fit: impacto da frota combinada vs bots isolados.

Combina retornos diarios IS (risk-weighted pelos tiers ativos) e compara DD/FR
do portfólio com a soma dos riscos individuais.

  ./run.sh portfolio/portfolio_fit.py
  ./run.sh portfolio/portfolio_fit.py --validation-dir ValidationExports
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd

from portfolio.correlation_matrix import PortfolioCorrelationAnalyzer
from portfolio.promotion_criteria import TIER_FULL, TIER_LAB, TIER_MONITOR, evaluate_fleet
from portfolio.validation_engine import PortfolioValidationEngine

DEPOSIT = 10_000.0


@dataclass
class PortfolioFitReport:
    active_slugs: list[str] = field(default_factory=list)
    combined_return_pct: float = 0.0
    combined_fr: float = 0.0
    combined_mc_dd_95: float = 0.0
    max_individual_dd: float = 0.0
    diversification_ratio: float = 0.0
    agg_risk_pct: float = 0.0
    high_corr_pairs: list[tuple[str, str, float]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _load_is_daily(validation_dir: Path, slug: str) -> pd.Series | None:
    path = validation_dir / f"{slug}_is2025.csv"
    if not path.exists():
        return None
    df = pd.read_csv(path, parse_dates=["date"])
    if df.empty:
        return None
    daily = df.groupby(df["date"].dt.date)["pnl_percent"].sum()
    daily.name = slug
    return daily


def _active_fleet(
    validation_dir: Path,
    journal_path: Path,
) -> list[tuple[str, float]]:
    promos = evaluate_fleet(validation_dir=validation_dir, journal_path=journal_path)
    active = [
        (p.slug, p.risk_pct)
        for p in promos
        if p.tier in (TIER_FULL, TIER_MONITOR)
    ]
    if not active:
        from portfolio.promotion_criteria import FLEET

        return [(slug, risk) for slug, (_, _, risk) in FLEET.items()]
    return active


def evaluate_portfolio_fit(
    validation_dir: Path = Path("ValidationExports"),
    journal_path: Path = Path("Reports/forward_journal.csv"),
    *,
    deposit: float = DEPOSIT,
) -> PortfolioFitReport:
    report = PortfolioFitReport()
    active = _active_fleet(validation_dir, journal_path)
    report.active_slugs = [s for s, _ in active]
    report.agg_risk_pct = sum(r for _, r in active)

    series_list: list[pd.Series] = []
    weights: list[float] = []
    individual_dds: list[float] = []

    for slug, risk in active:
        daily = _load_is_daily(validation_dir, slug)
        if daily is None:
            report.notes.append(f"{slug}: sem CSV IS")
            continue
        series_list.append(daily)
        weights.append(risk)
        eng = PortfolioValidationEngine(
            pd.DataFrame({"date": daily.index, "pnl_percent": daily.values}),
            deposit=deposit,
        )
        dd = abs(eng.calcular_drawdown_maximo(eng.returns))
        individual_dds.append(dd)

    if not series_list:
        report.notes.append("nenhum CSV IS disponivel — rode validate_portfolio.py --wfa")
        return report

    master = pd.concat(series_list, axis=1).fillna(0.0)
    w = np.array(weights, dtype=float)
    w = w / w.sum()
    combined_daily = (master * w).sum(axis=1)

    combined_df = pd.DataFrame(
        {"date": combined_daily.index, "pnl_percent": combined_daily.values}
    )
    engine = PortfolioValidationEngine(combined_df, deposit=deposit)
    curve = engine.analisar_estagnacao_e_metricas()
    mc = engine.simular_monte_carlo()

    report.combined_return_pct = float(curve.get("total_return_percent", 0.0))
    report.combined_fr = float(curve.get("fator_recuperacao", 0.0))
    report.combined_mc_dd_95 = float(mc.get("mc_expected_drawdown_95ci", 0.0))
    report.max_individual_dd = max(individual_dds) if individual_dds else 0.0

    port_dd = abs(engine.calcular_drawdown_maximo(engine.returns))
    if report.max_individual_dd > 0:
        report.diversification_ratio = port_dd / report.max_individual_dd

    analyzer = PortfolioCorrelationAnalyzer(validation_dir)
    if analyzer.carregar_retornos_estrategias(pattern="*_is2025.csv"):
        matrix = analyzer.master_df.corr(method="pearson")
        bots = list(matrix.columns)
        for i in range(len(bots)):
            for j in range(i + 1, len(bots)):
                score = float(matrix.iloc[i, j])
                if score > 0.6:
                    report.high_corr_pairs.append((bots[i], bots[j], score))

    if report.diversification_ratio < 0.85:
        report.notes.append("portfólio diversifica DD vs pior bot isolado")
    elif report.diversification_ratio > 1.0:
        report.notes.append("DD combinado pior que bots isolados — revisar correlacao")

    if report.high_corr_pairs:
        report.notes.append(f"{len(report.high_corr_pairs)} par(es) com correlacao > 0.60")

    if report.agg_risk_pct > 5.0:
        report.notes.append(f"risco agregado {report.agg_risk_pct:.1f}% — acima do teto sugerido 4.5%")

    return report


def print_portfolio_fit(report: PortfolioFitReport) -> None:
    print("\n" + "=" * 72)
    print("PORTFOLIO FIT — FROTA COMBINADA IS (Cap.08)")
    print("=" * 72)
    slugs = ", ".join(report.active_slugs) or "—"
    print(f"Ativos (FULL+MONITOR): {slugs}")
    print(f"Risco agregado stops:  ~{report.agg_risk_pct:.1f}%")
    print(f"Retorno IS combinado:  {report.combined_return_pct:+.2f}%")
    print(f"FR combinado:          {report.combined_fr:.2f}")
    print(f"MC DD 95% combinado:   {report.combined_mc_dd_95 * 100:.2f}%")
    print(f"DD max bot isolado:    {report.max_individual_dd * 100:.2f}%")
    print(f"Ratio diversificacao:  {report.diversification_ratio:.2f} (<1 = beneficio)")

    if report.high_corr_pairs:
        print("\nCorrelacoes altas (>0.60):")
        for b1, b2, score in report.high_corr_pairs:
            print(f"  • {b1} x {b2} = {score:.2f}")

    if report.notes:
        print("\nNotas:")
        for n in report.notes:
            print(f"  - {n}")
    else:
        print("\n[NORMAL] Frota dentro do perfil de diversificacao esperado.")


def main() -> None:
    p = argparse.ArgumentParser(description="Portfolio fit Cap.08")
    p.add_argument("--validation-dir", default="ValidationExports")
    p.add_argument("--journal", default="Reports/forward_journal.csv")
    args = p.parse_args()

    report = evaluate_portfolio_fit(
        validation_dir=ROOT / args.validation_dir,
        journal_path=ROOT / args.journal,
    )
    print_portfolio_fit(report)


if __name__ == "__main__":
    main()
