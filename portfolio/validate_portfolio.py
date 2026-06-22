"""Validacao institucional da frota locked — Monte Carlo + correlacao.

  ./run.sh portfolio/validate_portfolio.py              # IS 2025 de todos
  ./run.sh portfolio/validate_portfolio.py --wfa        # IS + OOS + WFE
  ./run.sh portfolio/validate_portfolio.py --corr       # so matriz de correlacao

Exporta CSVs em ValidationExports/ para uso offline.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import MetaTrader5 as mt5

from breakout_bot.engine import BreakoutEngine
from breakout_bot.profiles import apply as apply_breakout
from breakout_bot.profiles import load as load_breakout
from breakout_bot.profiles import core as breakout_core
from didi_bot.engine import DidiBotEngine
from didi_bot.profiles import apply as apply_didi
from didi_bot.profiles import load as load_didi
from didi_bot.profiles import v14_strict_core as didi_core
from mt5_connect import connect_mt5
from orb_bot.engine import ORBEngine
from orb_bot.profiles import apply as apply_orb
from orb_bot.profiles import load as load_orb
from orb_bot.profiles import core as orb_core
from portfolio.validate_runner import run_correlation_matrix, validate_tester, validate_walk_forward
from smc_bot.engine import SMCEngine
from smc_bot.profiles import apply as apply_smc
from smc_bot.profiles import load as load_smc
from smc_bot.profiles import core as smc_core

IS_START, IS_END = "01.01.2025", "31.12.2025 23:59"
OOS_START, OOS_END = "01.01.2026", "05.06.2026 23:59"
IS_DAYS, OOS_DAYS = 365, 156

_LOCKED = (
    ("didi_eurusd", "didi", "eurusd_v14_strict", "EURUSD", "H1", didi_core),
    ("didi_audusd", "didi", "audusd_v14_strict", "AUDUSD", "H1", didi_core),
    ("breakout_gold", "breakout", "gold_locked", "GOLD", "H1", breakout_core),
    ("orb_us30", "orb", "us30_locked", "US30Cash", "M15", orb_core),
    ("smc_usdjpy", "smc", "usdjpy_locked", "USDJPY", "M15", smc_core),
)


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Validacao institucional frota locked")
    p.add_argument("--wfa", action="store_true", help="Roda IS + OOS e calcula WFE")
    p.add_argument("--corr", action="store_true", help="So matriz de correlacao (CSVs existentes)")
    p.add_argument("--only", choices=[s[0] for s in _LOCKED], help="Uma estrategia")
    p.add_argument("--quiet", action="store_true", help="Menos logs do StrategyTester")
    return p.parse_args()


def _run_one(slug, kind, profile, symbol, tf, core, start, end, quiet: bool):
    from strategytester5.tester import StrategyTester

    if kind == "didi":
        apply_didi(load_didi(profile))
        engine_cls = DidiBotEngine
    elif kind == "breakout":
        apply_breakout(load_breakout(profile))
        engine_cls = BreakoutEngine
    elif kind == "orb":
        apply_orb(load_orb(profile))
        engine_cls = ORBEngine
    elif kind == "smc":
        apply_smc(load_smc(profile))
        engine_cls = SMCEngine
    else:
        raise ValueError(kind)

    cfg = {
        "bot_name": f"{slug} [{start}]",
        "symbols": [symbol],
        "timeframe": tf,
        "start_date": start,
        "end_date": end,
        "modelling": core.BACKTEST_RANGE["modelling"],
        "leverage": core.BACKTEST_RANGE["leverage"],
        "deposit": core.BACKTEST_RANGE["deposit"],
    }

    connect_mt5()
    tester = StrategyTester(
        tester_config=cfg,
        mt5_instance=mt5,
        logging_level=logging.WARNING if quiet else logging.INFO,
    )
    engine = engine_cls(tester.simulated_mt5, symbols=[symbol])
    print(f"\n>>> {slug} | {start} -> {end}")
    tester.run(engine.tick)
    period = "oos2026" if start.startswith("01.01.2026") else "is2025"
    result = validate_tester(tester, f"{slug}_{period}", export_csv=True)
    mt5.shutdown()
    return result


def main() -> None:
    args = _parse_args()

    if args.corr:
        run_correlation_matrix()
        return

    bots = [b for b in _LOCKED if not args.only or b[0] == args.only]

    if args.wfa:
        for slug, kind, profile, symbol, tf, core in bots:
            is_res = _run_one(slug, kind, profile, symbol, tf, core, IS_START, IS_END, args.quiet)
            oos_res = _run_one(slug, kind, profile, symbol, tf, core, OOS_START, OOS_END, args.quiet)
            validate_walk_forward(is_res, oos_res, is_days=IS_DAYS, oos_days=OOS_DAYS)
        run_correlation_matrix()
        return

    for slug, kind, profile, symbol, tf, core in bots:
        _run_one(slug, kind, profile, symbol, tf, core, IS_START, IS_END, args.quiet)

    run_correlation_matrix()


if __name__ == "__main__":
    main()
