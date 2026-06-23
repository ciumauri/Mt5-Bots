"""Hook unificado — acopla validacao institucional ao final de qualquer backtest."""

from __future__ import annotations

from pathlib import Path

from portfolio.correlation_matrix import PortfolioCorrelationAnalyzer
from portfolio.tester_trades import export_trades_csv, trades_df_from_tester
from portfolio.validation_engine import PortfolioValidationEngine, ValidationCriteria


def validate_tester(
    tester,
    slug: str,
    *,
    deposit: float | None = None,
    export_csv: bool = True,
    output_dir: str | Path = "ValidationExports",
    criteria: ValidationCriteria | None = None,
    print_report: bool = True,
) -> dict:
    """Extrai trades, exporta CSV, roda Monte Carlo + metricas de robustez."""
    dep = float(deposit or tester.tester_config["deposit"])
    df = trades_df_from_tester(tester, deposit=dep)

    if export_csv and not df.empty:
        path = export_trades_csv(df, slug, output_dir)
        if print_report:
            print(f"[VALIDATION] Trades exportados: {path} ({len(df)} trades)")

    engine = PortfolioValidationEngine(df, deposit=dep)
    mc = engine.simular_monte_carlo()
    curve = engine.analisar_estagnacao_e_metricas()
    veredict = engine.veredito(criteria)

    if print_report:
        _print_veredict(slug, mc, curve, veredict)

    return {"slug": slug, "trades_df": df, "mc": mc, "curve": curve, "veredict": veredict}


def validate_walk_forward(
    is_result: dict,
    oos_result: dict,
    *,
    is_days: int,
    oos_days: int,
    deposit: float = 10_000.0,
    min_wfe_pct: float = 70.0,
    min_oos_trades: int = 5,
) -> dict:
    """Compara IS vs OOS apos dois backtests separados."""
    is_net = is_result["curve"].get("total_return_usd", 0.0)
    oos_net = oos_result["curve"].get("total_return_usd", 0.0)
    oos_trades = int(oos_result["curve"].get("total_trades", 0))
    wfe = PortfolioValidationEngine.walk_forward_efficiency(
        is_net, oos_net, is_days, oos_days, deposit=deposit
    )

    print("\n=== WALK-FORWARD EFFICIENCY ===")
    print(f"IS anualizado:  {wfe['is_annual_pct']:+.2f}%")
    print(f"OOS anualizado: {wfe['oos_annual_pct']:+.2f}%")
    print(f"OOS trades:     {oos_trades}")
    print(f"WFE:            {wfe['wfe_pct']:.1f}%  (meta >= {min_wfe_pct:.0f}%)")
    if oos_trades < min_oos_trades:
        print(
            f"=> [WFE INCONCLUSIVO] OOS com {oos_trades} trades "
            f"(minimo {min_oos_trades} para WFE confiavel)."
        )
        wfe["aprovada"] = None
    else:
        wfe["aprovada"] = wfe["wfe_pct"] >= min_wfe_pct
    return wfe


def run_correlation_matrix(output_dir: str | Path = "ValidationExports") -> None:
    PortfolioCorrelationAnalyzer(output_dir).gerar_matriz()


def _print_veredict(slug: str, mc: dict, curve: dict, veredict: dict) -> None:
    print(f"\n=== VEREDITO DE ROBUSTEZ — {slug} ===")
    if not curve:
        print("Sem trades fechados — validacao ignorada.")
        return

    print(f"Retorno:            {curve['total_return_percent']:+.2f}% (${curve['total_return_usd']:+.2f})")
    print(f"Trades:             {curve['total_trades']}")
    print(f"Win rate:           {curve['win_rate'] * 100:.1f}%")
    print(f"Fator Recuperacao:  {curve['fator_recuperacao']:.2f}")
    print(f"Profit Factor:      {curve['fator_lucro_bruto']:.2f}")
    print(f"Estagnacao max:     {curve['max_estagnacao_trades']} trades / {curve['max_estagnacao_dias']} dias")
    print("-" * 42)
    print(f"DD historico:       {mc['mc_max_drawdown_historical'] * 100:.2f}%")
    print(f"DD Monte Carlo 95%: {mc['mc_expected_drawdown_95ci'] * 100:.2f}%")
    print(f"Pior cauda MC:      {mc['mc_worst_case_simulated'] * 100:.2f}%")

    min_trades = veredict.get("criteria", ValidationCriteria()).min_trades_for_verdict
    if veredict.get("motivo") == "amostra_insuficiente":
        print(
            f"=> [AMOSTRA INSUFICIENTE] {curve['total_trades']} trades "
            f"(minimo {min_trades} para veredito estatistico)."
        )
        print("   Metricas exibidas acima sao informativas — nao reprova o bot.")
    elif veredict["aprovada"]:
        print("=> [APROVADA] Passou nos criterios de estresse estatistico.")
    else:
        print("=> [REJEITADA] Falha nos criterios de estresse estatistico.")
        for k, ok in veredict.get("checks", {}).items():
            if not ok:
                print(f"   - falhou: {k}")
