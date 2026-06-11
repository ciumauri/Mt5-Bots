"""Backtest SMC Sniper M15 — perfil exploratorio ou core.

  ./run.sh smc_bot/backtest_symbol.py
  ./run.sh smc_bot/backtest_symbol.py eurusd_locked
  ./run.sh smc_bot/backtest_symbol.py gold_exploratory
  ./run.sh smc_bot/backtest_symbol.py us30_exploratory
  ./run.sh smc_bot/backtest_symbol.py gbpusd_exploratory
  ./run.sh smc_bot/backtest_symbol.py usdjpy_exploratory
  ./run.sh smc_bot/backtest_symbol.py audusd_exploratory
"""

import os
import sys
import time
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


def _avg_rr(stats) -> float:
    if stats.loss_trades <= 0 or stats.gross_loss == 0:
        return 0.0
    avg_win = stats.gross_profit / max(stats.profit_trades, 1)
    avg_loss = abs(stats.gross_loss) / stats.loss_trades
    return avg_win / avg_loss if avg_loss > 0 else 0.0


def _resolve_profile() -> str:
    profile = (
        sys.argv[1]
        if len(sys.argv) > 1
        else os.getenv("SMC_PROFILE", "core")
    ).lower().replace(".py", "")
    valid = (
        "core",
        "eurusd_locked",
        "gold_exploratory",
        "us30_exploratory",
        "gbpusd_exploratory",
        "usdjpy_exploratory",
        "audusd_exploratory",
    )
    if profile not in valid:
        raise SystemExit(f"Perfil invalido: {profile!r}. Use: {', '.join(valid)}")
    return profile


def main() -> None:
    from strategytester5.tester import StrategyTester

    profile_name = _resolve_profile()
    apply(load(profile_name))
    symbol = config.SYMBOL

    tester_config = {
        "bot_name": f"{config.BOT_VERSION} IS2025",
        "symbols": [symbol],
        **config.BACKTEST_RANGE,
        "start_date": "01.01.2025",
        "end_date": "31.12.2025 23:59",
    }

    connect_mt5()

    tester = StrategyTester(
        tester_config=tester_config,
        mt5_instance=mt5,
        logging_level=logging.WARNING,
    )

    engine = SMCEngine(tester.simulated_mt5, symbols=[symbol])

    london = "ON" if config.ACEITA_LONDON else "OFF"
    ny = "ON" if config.ACEITA_NY else "OFF"
    tp_mode = f"RR{config.TARGET_RR}" if not config.USAR_ALVO_ESTRUTURAL else "PDH/PDL"
    print(
        f"SMC Sniper M15 {symbol} [{profile_name}] | Londres={london} NY={ny} | "
        f"TP={tp_mode} | body>={config.MIN_BODY_RATIO} min_fvg={config.MIN_FVG_PIPS}p | "
        f"model={config.BACKTEST_RANGE['modelling']} | HL-sim M15 | "
        f"{tester_config['start_date']} -> {tester_config['end_date']}\n"
    )

    t0 = time.perf_counter()
    stats = tester.run(engine.tick)
    elapsed = time.perf_counter() - t0

    if stats is None:
        print("\nERRO: StrategyTester retornou None (verifique historico M1/M15 no MT5).")
        mt5.shutdown()
        raise SystemExit(1)

    wr = (100.0 * stats.profit_trades / stats.total_trades) if stats.total_trades else 0.0
    rr = _avg_rr(stats)

    print(
        f"\nResultado: net={stats.net_profit:+.2f} trades={stats.total_trades} "
        f"WR={wr:.1f}% DD={stats.balance_drawdown_relative:.2f}% "
        f"RR_medio={rr:.2f} tempo={elapsed:.1f}s"
    )
    mt5.shutdown()


if __name__ == "__main__":
    main()
