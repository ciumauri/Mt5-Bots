"""Backtest SMC Sniper — perfil customizavel.

  ./run.sh portfolio/backtest_smc.py --profile usdjpy_locked
  ./run.sh portfolio/backtest_smc.py --profile usdjpy_locked --from 01.01.2024 --to 31.12.2025
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import logging

import MetaTrader5 as mt5

from mt5_connect import connect_mt5
from smc_bot import config
from smc_bot.engine import SMCEngine
from smc_bot.profiles import apply, load
from smc_bot.profiles import core as smc_core


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Backtest SMC Sniper")
    p.add_argument("--profile", default="usdjpy_locked")
    p.add_argument("--from", dest="start_date", default="01.01.2024")
    p.add_argument("--to", dest="end_date", default="31.12.2025 23:59")
    p.add_argument("--risk", type=float, default=None, help="Override risco %% (ex: 0.5 live)")
    p.add_argument("--no-validate", action="store_true")
    return p.parse_args()


def _avg_rr(stats) -> float:
    if stats.loss_trades <= 0 or stats.gross_loss == 0:
        return 0.0
    avg_win = stats.gross_profit / max(stats.profit_trades, 1)
    avg_loss = abs(stats.gross_loss) / stats.loss_trades
    return avg_win / avg_loss if avg_loss > 0 else 0.0


def main() -> None:
    from strategytester5.tester import StrategyTester
    from portfolio.validate_runner import _print_veredict
    from portfolio.validation_engine import PortfolioValidationEngine
    from portfolio.tester_trades import export_trades_csv, trades_df_from_tester

    args = _parse_args()
    apply(load(args.profile))
    if args.risk is not None:
        config.RISK_PERCENT = args.risk

    deposit = float(smc_core.BACKTEST_RANGE["deposit"])
    tester_config = {
        "bot_name": f"{config.BOT_VERSION} [{args.profile}]",
        "symbols": [config.SYMBOL],
        "timeframe": "M15",
        "start_date": args.start_date,
        "end_date": args.end_date,
        "modelling": smc_core.BACKTEST_RANGE["modelling"],
        "leverage": smc_core.BACKTEST_RANGE["leverage"],
        "deposit": deposit,
    }

    connect_mt5()
    tester = StrategyTester(
        tester_config=tester_config,
        mt5_instance=mt5,
        logging_level=logging.WARNING,
    )
    engine = SMCEngine(tester.simulated_mt5, symbols=[config.SYMBOL])

    london = "ON" if config.ACEITA_LONDON else "OFF"
    ny = "ON" if config.ACEITA_NY else "OFF"
    print(
        f"=== SMC BACKTEST [{args.profile}] ===\n"
        f"{config.SYMBOL} M15 | risco={config.RISK_PERCENT}% | "
        f"Londres={london} NY={ny} | RR={config.TARGET_RR} | "
        f"{args.start_date} -> {args.end_date}\n"
    )

    t0 = time.perf_counter()
    stats = tester.run(engine.tick)
    elapsed = time.perf_counter() - t0
    mt5.shutdown()

    if stats is None:
        raise SystemExit("StrategyTester retornou None")

    wr = (100.0 * stats.profit_trades / stats.total_trades) if stats.total_trades else 0.0
    rr = _avg_rr(stats)
    print(
        f"Resultado: net={stats.net_profit:+.2f} trades={stats.total_trades} "
        f"WR={wr:.1f}% DD={stats.balance_drawdown_relative:.2f}% "
        f"RR_medio={rr:.2f} tempo={elapsed:.1f}s"
    )

    if args.no_validate:
        return

    slug = f"smc_{args.profile}_custom"
    df = trades_df_from_tester(tester, deposit=deposit)
    path = export_trades_csv(df, slug)
    print(f"[VALIDATION] Trades exportados: {path} ({len(df)} trades)")

    eng = PortfolioValidationEngine(df, deposit=deposit)
    mc = eng.simular_monte_carlo()
    curve = eng.analisar_estagnacao_e_metricas()
    veredict = eng.veredito()
    _print_veredict(slug, mc, curve, veredict)


if __name__ == "__main__":
    main()
