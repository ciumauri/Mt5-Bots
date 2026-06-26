"""Compara variantes A/B vs baseline — Cycles GOLD.

  ./run.sh cycles_bot/compare_variants.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from portfolio.backtest_cycles import _parse_mt5_date  # noqa: E402

import MetaTrader5 as mt5
import pandas as pd

from cycles_bot import config
from cycles_bot.profiles import apply, load
from cycles_bot.simulator import simulate_dataframe, trades_to_validation_df
from mt5_connect import connect_mt5
from portfolio.validation_engine import PortfolioValidationEngine

VARIANTS = (
    ("baseline", "gold_cycles"),
    ("variante_a", "gold_cycles_no_virada_fatiado"),
    ("variante_b", "gold_cycles_purist"),
    ("hibrido_a700", "gold_cycles_a700"),
    ("hibrido_a700_tp2", "gold_cycles_a700_tp2"),
)


def _run_profile(name: str, profile: str, df: pd.DataFrame, point: float, deposit: float) -> dict:
    apply(load(profile))
    trades, balance = simulate_dataframe(df, point=point, deposit=deposit)
    net = balance - deposit
    wr = 100.0 * sum(1 for t in trades if t.pnl_usd > 0) / len(trades) if trades else 0.0
    val_df = trades_to_validation_df(trades)
    eng = PortfolioValidationEngine(val_df, deposit=deposit)
    curve = eng.analisar_estagnacao_e_metricas()
    mc = eng.simular_monte_carlo()
    return {
        "label": name,
        "profile": profile,
        "net": net,
        "trades": len(trades),
        "wr": wr,
        "pf": curve.get("fator_lucro_bruto", 0.0),
        "mc95": mc.get("mc_expected_drawdown_95ci", 0.0) * 100,
        "mc_worst": mc.get("mc_worst_case_simulated", 0.0) * 100,
        "viradas": sum(1 for t in trades if t.is_virada),
    }


def main() -> None:
    start = "01.01.2024"
    end = "31.12.2025 23:59"
    connect_mt5()
    symbol = "GOLD"
    mt5.symbol_select(symbol, True)
    point = float(mt5.symbol_info(symbol).point)
    s, e = _parse_mt5_date(start), _parse_mt5_date(end)
    rates = mt5.copy_rates_range(symbol, mt5.TIMEFRAME_M15, s, e)
    if rates is None or len(rates) == 0:
        raw = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M15, 0, 120_000)
        if raw is None:
            raise SystemExit("Sem dados")
        df_tmp = pd.DataFrame(raw)
        df_tmp["_dt"] = pd.to_datetime(df_tmp["time"], unit="s")
        mask = (df_tmp["_dt"] >= pd.Timestamp(s)) & (df_tmp["_dt"] <= pd.Timestamp(e))
        rates = df_tmp.loc[mask].drop(columns="_dt").to_records(index=False)
    mt5.shutdown()
    df = pd.DataFrame(rates)
    deposit = float(config.BACKTEST_RANGE["deposit"])

    print(f"=== COMPARATIVO CYCLES | {start} -> {end} ===\n")
    print(f"{'Variante':<14} {'Net':>9} {'Trades':>7} {'WR%':>6} {'PF':>5} {'MC95%':>7} {'Pior%':>7} {'Vir':>5}")
    print("-" * 68)

    for label, profile in VARIANTS:
        r = _run_profile(label, profile, df, point, deposit)
        print(
            f"{r['label']:<14} {r['net']:>+9.0f} {r['trades']:>7} {r['wr']:>5.1f}% "
            f"{r['pf']:>5.2f} {r['mc95']:>6.1f}% {r['mc_worst']:>6.1f}% {r['viradas']:>5}"
        )


if __name__ == "__main__":
    main()
