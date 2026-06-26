"""WFA Breakout GOLD — gold_locked vs gold_vol_guard lado a lado.

IS 2025 | OOS 2026 (ate hoje) | meta WFE >= 70%

  ./run.sh breakout_bot/wfa_vol_guard.py
  ./run.sh breakout_bot/wfa_vol_guard.py --only gold_vol_guard --quiet
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import MetaTrader5 as mt5

from breakout_bot import config
from breakout_bot.engine import BreakoutEngine
from breakout_bot.profiles import apply, load
from breakout_bot.profiles import core as breakout_core
from mt5_connect import connect_mt5
from portfolio.validate_runner import validate_tester, validate_walk_forward

IS_START = "01.01.2025"
IS_END = "31.12.2025 23:59"
OOS_START = "01.01.2026"
OOS_END = "25.06.2026 23:59"
SYMBOL = "GOLD"

_PROFILES = ("gold_locked", "gold_vol_guard", "gold_vol_guard_sp15")
_MIN_WFE = 70.0
_MIN_OOS_TRADES = 5


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="WFA Breakout GOLD locked vs vol_guard")
    p.add_argument("--only", choices=_PROFILES)
    p.add_argument("--quiet", action="store_true")
    return p.parse_args()


def _period_days(start: str, end: str) -> int:
    s = datetime.strptime(start, "%d.%m.%Y")
    e = datetime.strptime(end.split()[0], "%d.%m.%Y")
    return max((e - s).days + 1, 1)


def _run_period(profile: str, period: str, start: str, end: str, *, quiet: bool) -> dict:
    from strategytester5.tester import StrategyTester

    apply(load(profile))
    slug = f"breakout_{profile}_{period}"

    tester_config = {
        "bot_name": f"{config.BOT_VERSION} [{period.upper()}]",
        "symbols": [SYMBOL],
        "timeframe": "H1",
        "start_date": start,
        "end_date": end,
        "modelling": breakout_core.BACKTEST_RANGE["modelling"],
        "leverage": breakout_core.BACKTEST_RANGE["leverage"],
        "deposit": breakout_core.BACKTEST_RANGE["deposit"],
    }

    connect_mt5()
    tester = StrategyTester(
        tester_config=tester_config,
        mt5_instance=mt5,
        logging_level=logging.WARNING if quiet else logging.INFO,
    )
    engine = BreakoutEngine(tester.simulated_mt5, symbols=[SYMBOL])

    spike = getattr(config, "VOL_SPIKE_MIN", 1.0)
    ceil = getattr(config, "ATR_CEILING_RATIO", None)
    print(
        f"\n>>> [{profile}] {period.upper()} | W={config.WINDOW} S={config.SHIFT} "
        f"RR={config.RR_RATIO} | vol={config.USE_VOLUME_FILTER} spike={spike} "
        f"atr_ceil={ceil} | {start} -> {end}"
    )

    t0 = time.perf_counter()
    stats = tester.run(engine.tick)
    elapsed = time.perf_counter() - t0
    mt5.shutdown()

    if stats is None:
        raise SystemExit(f"StrategyTester retornou None para {profile} {period}")

    wr = (100.0 * stats.profit_trades / stats.total_trades) if stats.total_trades else 0.0
    print(
        f"    net={stats.net_profit:+.2f} trades={stats.total_trades} "
        f"WR={wr:.1f}% DD={stats.balance_drawdown_relative:.2f}% tempo={elapsed:.0f}s"
    )
    return validate_tester(tester, slug, print_report=True)


def _metric_row(label: str, curve: dict, mc: dict, veredict: dict) -> None:
    mc_tag = (
        "APROVADA"
        if veredict.get("aprovada") is True
        else ("INCONCL." if veredict.get("aprovada") is None else "REJEITADA")
    )
    print(
        f"{label:<28} {int(curve.get('total_trades', 0)):>6} "
        f"{curve.get('win_rate', 0) * 100:>6.1f}% "
        f"{curve.get('total_return_percent', 0):>+7.2f}% "
        f"{curve.get('fator_lucro_bruto', 0):>6.2f} "
        f"{mc.get('mc_max_drawdown_historical', 0) * 100:>6.2f}% "
        f"{mc.get('mc_expected_drawdown_95ci', 0) * 100:>7.2f}% {mc_tag:>10}"
    )


def _run_profile_wfa(profile: str, *, quiet: bool, is_days: int, oos_days: int) -> dict:
    print(f"\n{'#' * 60}\n# WFA — {profile}\n{'#' * 60}")

    is_res = _run_period(profile, "is2025", IS_START, IS_END, quiet=quiet)
    oos_res = _run_period(profile, "oos2026", OOS_START, OOS_END, quiet=quiet)

    wfe = validate_walk_forward(
        is_res,
        oos_res,
        is_days=is_days,
        oos_days=oos_days,
        deposit=float(breakout_core.BACKTEST_RANGE["deposit"]),
        min_wfe_pct=_MIN_WFE,
        min_oos_trades=_MIN_OOS_TRADES,
    )

    print("\n" + "=" * 78)
    print(f"{'Periodo':<28} {'Trades':>6} {'WR':>7} {'Net%':>8} {'PF':>6} {'DD%':>7} {'MC95%':>8} {'MC':>10}")
    print("-" * 78)
    _metric_row(f"{profile} IS2025", is_res["curve"], is_res["mc"], is_res["veredict"])
    _metric_row(f"{profile} OOS2026", oos_res["curve"], oos_res["mc"], oos_res["veredict"])
    print("=" * 78)

    return {"profile": profile, "is": is_res, "oos": oos_res, "wfe": wfe}


def main() -> None:
    args = _parse_args()
    profiles = [args.only] if args.only else list(_PROFILES)
    is_days = _period_days(IS_START, IS_END)
    oos_days = _period_days(OOS_START, OOS_END)

    print(
        f"=== WFA Breakout GOLD ===\n"
        f"IS:  {IS_START} -> {IS_END} ({is_days}d)\n"
        f"OOS: {OOS_START} -> {OOS_END} ({oos_days}d)\n"
        f"Perfis: {', '.join(profiles)} | meta WFE >= {_MIN_WFE:.0f}%"
    )

    results = [_run_profile_wfa(p, quiet=args.quiet, is_days=is_days, oos_days=oos_days) for p in profiles]

    if len(results) >= 2:
        print("\n--- COMPARATIVO WFE ---")
        for r in results:
            w = r["wfe"]
            tag = (
                "APROVADA"
                if w.get("aprovada") is True
                else ("INCONCLUSIVO" if w.get("aprovada") is None else "REPROVADA")
            )
            print(
                f"  {r['profile']:<26} WFE={w['wfe_pct']:>6.1f}%  "
                f"IS_anual={w['is_annual_pct']:+.2f}%  OOS_anual={w['oos_annual_pct']:+.2f}%  [{tag}]"
            )
        print("\n--- GOVERNANCA ---")
        print("  gold_locked: Tier FULL — permanece selado na frota demo.")
        best = max(
            (r for r in results if r["profile"] != "gold_locked"),
            key=lambda r: r["wfe"].get("wfe_pct", 0),
            default=None,
        )
        if best and best["wfe"].get("aprovada") is True:
            print(
                f"  {best['profile']}: melhor WFE lab — elegivel forward test "
                f"(magic {load(best['profile']).MAGIC_NUMBER})."
            )
        elif best and best["wfe"].get("aprovada") is None:
            print(f"  {best['profile']}: WFE inconclusivo — continuar coleta OOS.")
        else:
            print("  variantes vol_guard: WFE abaixo da meta — permanecem no lab.")


if __name__ == "__main__":
    main()
