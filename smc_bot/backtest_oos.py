"""Walk-forward SMC Sniper M15 — perfis locked.

  ./run.sh smc_bot/backtest_oos.py
  ./run.sh smc_bot/backtest_oos.py is2025
  ./run.sh smc_bot/backtest_oos.py oos2026
  ./run.sh smc_bot/backtest_oos.py gold_locked
  ./run.sh smc_bot/backtest_oos.py gold_locked is2025
  ./run.sh smc_bot/backtest_oos.py usdjpy_locked
  ./run.sh smc_bot/backtest_oos.py usdjpy_locked is2025
  ./run.sh smc_bot/backtest_oos.py eurusd_locked oos2026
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
from smc_bot.profiles import core

_PROFILES = ("eurusd_locked", "gold_locked", "usdjpy_locked")
_PERIODS = ("is2025", "oos2026")

_PERIOD_RANGE = {
    "is2025": ("01.01.2025", "31.12.2025 23:59"),
    "oos2026": ("01.01.2026", "05.06.2026 23:59"),
}


def _avg_rr(stats) -> float:
    if stats.loss_trades <= 0 or stats.gross_loss == 0:
        return 0.0
    avg_win = stats.gross_profit / max(stats.profit_trades, 1)
    avg_loss = abs(stats.gross_loss) / stats.loss_trades
    return avg_win / avg_loss if avg_loss > 0 else 0.0


def _resolve() -> tuple[str, str]:
    args = [a.lower().replace(".py", "") for a in sys.argv[1:]]
    env_profile = os.getenv("SMC_WF_PROFILE", "").lower()
    env_period = os.getenv("SMC_WF", "").lower()

    profile = "eurusd_locked"
    period = "oos2026"

    for arg in args:
        if arg in _PROFILES:
            profile = arg
        elif arg in _PERIODS:
            period = arg

    if env_profile in _PROFILES:
        profile = env_profile
    if env_period in _PERIODS:
        period = env_period

    return profile, period


def main() -> None:
    from strategytester5.tester import StrategyTester

    profile_name, period = _resolve()
    apply(load(profile_name))

    start, end = _PERIOD_RANGE[period]
    label = "IS2025" if period == "is2025" else "OOS2026"
    bot_name = f"{config.BOT_VERSION} {label}"

    tester_config = {
        "bot_name": bot_name,
        "symbols": [config.SYMBOL],
        "timeframe": "M15",
        "start_date": start,
        "end_date": end,
        "modelling": core.BACKTEST_RANGE["modelling"],
        "leverage": core.BACKTEST_RANGE["leverage"],
        "deposit": core.BACKTEST_RANGE["deposit"],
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
    tp_mode = (
        f"RR{config.RR_MIN}-{config.RR_MAX} ATR"
        if getattr(config, "USE_REGIME_ADAPTIVE_TP", False)
        else f"RR{config.TARGET_RR}"
    )
    print(
        f"SMC Sniper [{profile_name}] | {period} | {config.SYMBOL} | "
        f"risco={config.RISK_PERCENT}% | Londres={london} NY={ny} | "
        f"TP={tp_mode} | body>={config.MIN_BODY_RATIO} "
        f"min_fvg={config.MIN_FVG_PIPS}p | HL-sim M15 | {start} -> {end}\n"
    )

    t0 = time.perf_counter()
    stats = tester.run(engine.tick)
    elapsed = time.perf_counter() - t0

    if stats is None:
        print("\nERRO: StrategyTester retornou None (verifique historico M15 no MT5).")
        mt5.shutdown()
        raise SystemExit(1)

    wr = (100.0 * stats.profit_trades / stats.total_trades) if stats.total_trades else 0.0
    rr = _avg_rr(stats)
    print(
        f"\nResultado: net={stats.net_profit:+.2f} trades={stats.total_trades} "
        f"WR={wr:.1f}% DD={stats.balance_drawdown_relative:.2f}% "
        f"RR_medio={rr:.2f} tempo={elapsed:.1f}s"
    )

    from portfolio.validate_runner import validate_tester

    validate_tester(tester, f"smc_{profile_name}_{period}")

    mt5.shutdown()


if __name__ == "__main__":
    main()
