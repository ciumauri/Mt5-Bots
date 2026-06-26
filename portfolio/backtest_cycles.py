"""Backtest Teoria dos Ciclos — GOLD (laboratório).

  ./run.sh portfolio/backtest_cycles.py
  ./run.sh portfolio/backtest_cycles.py --from 01.01.2024 --to 01.06.2026
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import MetaTrader5 as mt5
import pandas as pd

from cycles_bot import config
from cycles_bot.profiles import apply, load
from cycles_bot.simulator import simulate_dataframe, trades_to_validation_df
from mt5_connect import connect_mt5
from portfolio.validation_engine import PortfolioValidationEngine


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Backtest Teoria dos Ciclos — GOLD")
    p.add_argument("--from", dest="start_date", default=config.BACKTEST_RANGE["start_date"])
    p.add_argument("--to", dest="end_date", default=config.BACKTEST_RANGE["end_date"])
    p.add_argument("--profile", default="gold_cycles")
    p.add_argument("--no-validate", action="store_true")
    return p.parse_args()


def _parse_mt5_date(s: str) -> datetime:
    s = s.strip()
    for fmt in ("%d.%m.%Y %H:%M", "%d.%m.%Y"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    raise ValueError(f"Data invalida: {s}")


def main() -> None:
    args = _parse_args()
    apply(load(args.profile))

    connect_mt5()
    symbol = config.SYMBOL
    if not mt5.symbol_select(symbol, True):
        raise SystemExit(f"Nao foi possivel selecionar {symbol}: {mt5.last_error()}")

    info = mt5.symbol_info(symbol)
    point = float(info.point) if info else 0.01

    start = _parse_mt5_date(args.start_date)
    end = _parse_mt5_date(args.end_date)
    rates = mt5.copy_rates_range(symbol, config.TIMEFRAME, start, end)
    if rates is None or len(rates) == 0:
        # Fallback: histórico via pos + filtro de datas
        raw = mt5.copy_rates_from_pos(symbol, config.TIMEFRAME, 0, 120_000)
        if raw is not None and len(raw) > 0:
            df_tmp = pd.DataFrame(raw)
            df_tmp["_dt"] = pd.to_datetime(df_tmp["time"], unit="s")
            mask = (df_tmp["_dt"] >= pd.Timestamp(start)) & (df_tmp["_dt"] <= pd.Timestamp(end))
            rates = df_tmp.loc[mask].drop(columns="_dt").to_records(index=False)
    mt5.shutdown()

    if rates is None or len(rates) == 0:
        raise SystemExit(f"Sem dados M15 para {symbol}: {mt5.last_error()}")

    df = pd.DataFrame(rates)
    print(
        f"=== CYCLES THEORY [{args.profile}] ===\n"
        f"{symbol} M15 | CA {config.CA_BARS} velas @ {config.CA_OPEN_HOUR:02d}:"
        f"{config.CA_OPEN_MINUTE:02d} | max CA={config.MAX_CA_NORMAL_POINTS:.0f} pts | "
        f"virada={'ON' if config.ALLOW_VIRADA_MAO else 'OFF'}\n"
        f"Periodo: {args.start_date} -> {args.end_date} | barras={len(df)}\n"
    )

    trades, final_balance = simulate_dataframe(
        df,
        point=point,
        deposit=float(config.BACKTEST_RANGE["deposit"]),
        max_ca_points=config.MAX_CA_NORMAL_POINTS,
    )

    if not trades:
        print("Nenhum trade simulado.")
        return

    wins = sum(1 for t in trades if t.pnl_usd > 0)
    wr = 100.0 * wins / len(trades)
    net = final_balance - float(config.BACKTEST_RANGE["deposit"])
    viradas = sum(1 for t in trades if t.is_virada)
    fatiados = sum(1 for t in trades if t.fatiado)

    print(
        f"Resultado: net={net:+.2f} | saldo={final_balance:.2f} | "
        f"trades={len(trades)} WR={wr:.1f}% | viradas={viradas} | dias fatiados={fatiados}"
    )

    val_df = trades_to_validation_df(trades)
    slug = f"cycles_{args.profile}"

    out_dir = ROOT / "ValidationExports"
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / f"{slug}.csv"
    export = val_df[["date", "pnl_percent"]].copy()
    export["date"] = pd.to_datetime(export["date"]).dt.strftime("%Y-%m-%d")
    export.to_csv(csv_path, index=False)
    print(f"[VALIDATION] Trades exportados: {csv_path} ({len(trades)} trades)")

    if args.no_validate:
        return

    dep = float(config.BACKTEST_RANGE["deposit"])
    engine = PortfolioValidationEngine(val_df, deposit=dep)
    mc = engine.simular_monte_carlo()
    curve = engine.analisar_estagnacao_e_metricas()
    veredict = engine.veredito()

    from portfolio.validate_runner import _print_veredict

    _print_veredict(slug, mc, curve, veredict)


if __name__ == "__main__":
    main()
