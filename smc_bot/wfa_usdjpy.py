"""Walk-Forward Analysis SMC USDJPY — locked vs anti_panic lado a lado.

IS 2025 | OOS 2026 (ate hoje) | WFE >= 70% para promocao na frota demo.

  ./run.sh smc_bot/wfa_usdjpy.py
  ./run.sh smc_bot/wfa_usdjpy.py --only usdjpy_anti_panic
  ./run.sh smc_bot/wfa_usdjpy.py --quiet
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
from portfolio.validate_runner import validate_tester, validate_walk_forward

IS_START = "01.01.2025"
IS_END = "31.12.2025 23:59"
OOS_START = "01.01.2026"
OOS_END = "25.06.2026 23:59"

_PROFILES = ("usdjpy_locked", "usdjpy_anti_panic")
_MIN_WFE = 70.0
_MIN_OOS_TRADES = 5


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="WFA SMC USDJPY locked vs anti_panic")
    p.add_argument(
        "--only",
        choices=_PROFILES,
        help="Roda um perfil apenas (default: ambos)",
    )
    p.add_argument("--quiet", action="store_true", help="Menos logs do StrategyTester")
    return p.parse_args()


def _period_days(start: str, end: str) -> int:
    fmt = "%d.%m.%Y"
    s = datetime.strptime(start, fmt)
    e = datetime.strptime(end.split()[0], fmt)
    return max((e - s).days + 1, 1)


def _run_period(profile: str, period: str, start: str, end: str, *, quiet: bool) -> dict:
    from strategytester5.tester import StrategyTester

    apply(load(profile))
    slug = f"smc_{profile}_{period}"

    tester_config = {
        "bot_name": f"{config.BOT_VERSION} [{period.upper()}]",
        "symbols": [config.SYMBOL],
        "timeframe": "M15",
        "start_date": start,
        "end_date": end,
        "modelling": smc_core.BACKTEST_RANGE["modelling"],
        "leverage": smc_core.BACKTEST_RANGE["leverage"],
        "deposit": smc_core.BACKTEST_RANGE["deposit"],
    }

    connect_mt5()
    tester = StrategyTester(
        tester_config=tester_config,
        mt5_instance=mt5,
        logging_level=logging.WARNING if quiet else logging.INFO,
    )
    engine = SMCEngine(tester.simulated_mt5, symbols=[config.SYMBOL])

    london = "ON" if config.ACEITA_LONDON else "OFF"
    ny = "ON" if config.ACEITA_NY else "OFF"
    print(
        f"\n>>> [{profile}] {period.upper()} | {config.SYMBOL} M15 | "
        f"risco={config.RISK_PERCENT}% | Londres={london} NY={ny} | "
        f"RR={config.TARGET_RR} | {start} -> {end}"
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


def _metric_row(label: str, curve: dict, mc: dict, veredict: dict) -> dict:
    return {
        "label": label,
        "trades": int(curve.get("total_trades", 0)),
        "wr": curve.get("win_rate", 0) * 100,
        "net_pct": curve.get("total_return_percent", 0),
        "pf": curve.get("fator_lucro_bruto", 0),
        "dd_hist": mc.get("mc_max_drawdown_historical", 0) * 100,
        "mc_95": mc.get("mc_expected_drawdown_95ci", 0) * 100,
        "aprovada": veredict.get("aprovada"),
    }


def _print_comparison_table(rows: list[dict]) -> None:
    print("\n" + "=" * 78)
    print(f"{'Periodo':<22} {'Trades':>6} {'WR':>7} {'Net%':>8} {'PF':>6} {'DD%':>7} {'MC95%':>8} {'MC':>10}")
    print("-" * 78)
    for r in rows:
        mc_tag = (
            "APROVADA"
            if r["aprovada"] is True
            else ("INCONCL." if r["aprovada"] is None else "REJEITADA")
        )
        print(
            f"{r['label']:<22} {r['trades']:>6} {r['wr']:>6.1f}% "
            f"{r['net_pct']:>+7.2f}% {r['pf']:>6.2f} {r['dd_hist']:>6.2f}% "
            f"{r['mc_95']:>7.2f}% {mc_tag:>10}"
        )
    print("=" * 78)


def _run_profile_wfa(profile: str, *, quiet: bool, is_days: int, oos_days: int) -> dict:
    print(f"\n{'#' * 60}\n# WFA — {profile}\n{'#' * 60}")

    is_res = _run_period(profile, "is2025", IS_START, IS_END, quiet=quiet)
    oos_res = _run_period(profile, "oos2026", OOS_START, OOS_END, quiet=quiet)

    wfe = validate_walk_forward(
        is_res,
        oos_res,
        is_days=is_days,
        oos_days=oos_days,
        deposit=float(smc_core.BACKTEST_RANGE["deposit"]),
        min_wfe_pct=_MIN_WFE,
        min_oos_trades=_MIN_OOS_TRADES,
    )

    rows = [
        _metric_row(
            f"{profile} IS2025",
            is_res["curve"],
            is_res["mc"],
            is_res["veredict"],
        ),
        _metric_row(
            f"{profile} OOS2026",
            oos_res["curve"],
            oos_res["mc"],
            oos_res["veredict"],
        ),
    ]
    _print_comparison_table(rows)

    return {
        "profile": profile,
        "is": is_res,
        "oos": oos_res,
        "wfe": wfe,
        "rows": rows,
    }


def main() -> None:
    args = _parse_args()
    profiles = [args.only] if args.only else list(_PROFILES)
    is_days = _period_days(IS_START, IS_END)
    oos_days = _period_days(OOS_START, OOS_END)

    print(
        f"=== WFA SMC USDJPY ===\n"
        f"IS:  {IS_START} -> {IS_END} ({is_days}d)\n"
        f"OOS: {OOS_START} -> {OOS_END} ({oos_days}d)\n"
        f"Perfis: {', '.join(profiles)} | meta WFE >= {_MIN_WFE:.0f}%"
    )

    results: list[dict] = []
    for profile in profiles:
        results.append(_run_profile_wfa(profile, quiet=args.quiet, is_days=is_days, oos_days=oos_days))

    if len(results) == 2:
        print("\n" + "=" * 78)
        print("COMPARATIVO WFE — locked vs anti_panic")
        print("=" * 78)
        for r in results:
            w = r["wfe"]
            tag = (
                "APROVADA"
                if w.get("aprovada") is True
                else ("INCONCLUSIVO" if w.get("aprovada") is None else "REPROVADA")
            )
            print(
                f"  {r['profile']:<22} WFE={w['wfe_pct']:>6.1f}%  "
                f"IS_anual={w['is_annual_pct']:+.2f}%  OOS_anual={w['oos_annual_pct']:+.2f}%  [{tag}]"
            )

        locked = next(r for r in results if r["profile"] == "usdjpy_locked")
        anti = next(r for r in results if r["profile"] == "usdjpy_anti_panic")
        print("\n--- VEREDITO PROMOCAO FROTA DEMO (slot 0.5%) ---")
        if anti["wfe"].get("aprovada") is True:
            print(
                "  usdjpy_anti_panic: WFE >= 70% — elegivel para substituir usdjpy_locked "
                "em portfolio/sniper_locked.py (forward test)."
            )
            if locked["wfe"].get("aprovada") is not True:
                print("  usdjpy_locked: WFE abaixo da meta — baseline mantem-se selado, nao promover.")
        elif anti["wfe"].get("aprovada") is None:
            print(
                f"  usdjpy_anti_panic: WFE inconclusivo "
                f"({anti['oos']['curve'].get('total_trades', 0)} trades OOS) — "
                "manter locked na frota; continuar coleta."
            )
        else:
            print(
                f"  usdjpy_anti_panic: WFE {anti['wfe']['wfe_pct']:.1f}% < {_MIN_WFE:.0f}% — "
                "permanece no lab; locked continua no slot 0.5%."
            )


if __name__ == "__main__":
    main()
