"""WFA Cycles GOLD — gold_cycles_a700 vs gold_cycles_v2 lado a lado.

IS 2025 | OOS 2026 | meta WFE >= 70%

  ./run.sh cycles_bot/wfa_cycles.py
  ./run.sh cycles_bot/wfa_cycles.py --only gold_cycles_v2 --quiet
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

import MetaTrader5 as mt5
import pandas as pd

from cycles_bot import config
from cycles_bot.profiles import apply, load
from cycles_bot.profiles import core as cycles_core
from cycles_bot.simulator import simulate_dataframe, trades_to_validation_df
from mt5_connect import connect_mt5
from portfolio.validate_runner import _print_veredict, validate_walk_forward
from portfolio.validation_engine import PortfolioValidationEngine

IS_START = "01.01.2025"
IS_END = "31.12.2025 23:59"
OOS_START = "01.01.2026"
OOS_END = "25.06.2026 23:59"
SYMBOL = "GOLD"

_PROFILES = ("gold_cycles_a700", "gold_cycles_v2")
_MIN_WFE = 70.0
_MIN_OOS_TRADES = 5


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="WFA Cycles GOLD a700 vs v2")
    p.add_argument("--only", choices=_PROFILES)
    p.add_argument("--quiet", action="store_true")
    return p.parse_args()


def _period_days(start: str, end: str) -> int:
    s = datetime.strptime(start, "%d.%m.%Y")
    e = datetime.strptime(end.split()[0], "%d.%m.%Y")
    return max((e - s).days + 1, 1)


def _parse_mt5_date(s: str) -> datetime:
    s = s.strip()
    for fmt in ("%d.%m.%Y %H:%M", "%d.%m.%Y"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    raise ValueError(f"Data invalida: {s}")


def _fetch_m15(start: str, end: str) -> tuple[pd.DataFrame, float]:
    connect_mt5()
    if not mt5.symbol_select(SYMBOL, True):
        raise SystemExit(f"Nao foi possivel selecionar {SYMBOL}: {mt5.last_error()}")

    info = mt5.symbol_info(SYMBOL)
    point = float(info.point) if info else 0.01
    start_dt = _parse_mt5_date(start)
    end_dt = _parse_mt5_date(end)

    rates = mt5.copy_rates_range(SYMBOL, config.TIMEFRAME, start_dt, end_dt)
    if rates is None or len(rates) == 0:
        raw = mt5.copy_rates_from_pos(SYMBOL, config.TIMEFRAME, 0, 120_000)
        if raw is not None and len(raw) > 0:
            df_tmp = pd.DataFrame(raw)
            df_tmp["_dt"] = pd.to_datetime(df_tmp["time"], unit="s")
            mask = (df_tmp["_dt"] >= pd.Timestamp(start_dt)) & (df_tmp["_dt"] <= pd.Timestamp(end_dt))
            rates = df_tmp.loc[mask].drop(columns="_dt").to_records(index=False)
    mt5.shutdown()

    if rates is None or len(rates) == 0:
        raise SystemExit(f"Sem dados M15 para {SYMBOL} ({start} -> {end})")

    return pd.DataFrame(rates), point


def _run_period(
    profile: str,
    period: str,
    start: str,
    end: str,
    df: pd.DataFrame,
    point: float,
    *,
    quiet: bool,
) -> dict:
    apply(load(profile))
    slug = f"cycles_{profile}_{period}"
    dep = float(cycles_core.BACKTEST_RANGE["deposit"])
    vol = getattr(config, "USE_VOL_GUARD", False)
    spike = getattr(config, "VOL_SPIKE_MIN", 1.0)
    ceil = getattr(config, "ATR_CEILING_RATIO", None)

    print(
        f"\n>>> [{profile}] {period.upper()} | CA max={config.MAX_CA_NORMAL_POINTS:.0f}pts | "
        f"virada_fatiado={getattr(config, 'VIRADA_ONLY_IF_NORMAL', False)} | "
        f"vol_guard={vol} spike={spike} atr_ceil={ceil} | {start} -> {end}"
    )

    t0 = time.perf_counter()
    trades, final_balance = simulate_dataframe(
        df,
        point=point,
        deposit=dep,
        max_ca_points=config.MAX_CA_NORMAL_POINTS,
    )
    elapsed = time.perf_counter() - t0

    if not trades:
        print(f"    Nenhum trade ({elapsed:.1f}s)")
        return {
            "slug": slug,
            "curve": {},
            "mc": {},
            "veredict": {"aprovada": False, "motivo": "sem trades"},
            "trades_df": pd.DataFrame(),
        }

    wins = sum(1 for t in trades if t.pnl_usd > 0)
    wr = 100.0 * wins / len(trades)
    net = final_balance - dep
    print(
        f"    net={net:+.2f} trades={len(trades)} WR={wr:.1f}% "
        f"viradas={sum(1 for t in trades if t.is_virada)} tempo={elapsed:.1f}s"
    )

    val_df = trades_to_validation_df(trades)
    out_dir = ROOT / "ValidationExports"
    out_dir.mkdir(parents=True, exist_ok=True)
    export = val_df[["date", "pnl_percent"]].copy()
    export["date"] = pd.to_datetime(export["date"]).dt.strftime("%Y-%m-%d")
    path = out_dir / f"{slug}.csv"
    export.to_csv(path, index=False)
    if not quiet:
        print(f"[VALIDATION] Trades exportados: {path} ({len(trades)} trades)")

    engine = PortfolioValidationEngine(val_df, deposit=dep)
    mc = engine.simular_monte_carlo()
    curve = engine.analisar_estagnacao_e_metricas()
    veredict = engine.veredito()
    _print_veredict(slug, mc, curve, veredict)

    return {"slug": slug, "curve": curve, "mc": mc, "veredict": veredict, "trades_df": val_df}


def _metric_row(label: str, curve: dict, mc: dict, veredict: dict) -> None:
    if not curve:
        print(f"{label:<30} {'—':>6} {'—':>7} {'—':>8} {'—':>6} {'—':>7} {'—':>8} {'—':>10}")
        return
    mc_tag = (
        "APROVADA"
        if veredict.get("aprovada") is True
        else ("INCONCL." if veredict.get("aprovada") is None else "REJEITADA")
    )
    print(
        f"{label:<30} {int(curve.get('total_trades', 0)):>6} "
        f"{curve.get('win_rate', 0) * 100:>6.1f}% "
        f"{curve.get('total_return_percent', 0):>+7.2f}% "
        f"{curve.get('fator_lucro_bruto', 0):>6.2f} "
        f"{mc.get('mc_max_drawdown_historical', 0) * 100:>6.2f}% "
        f"{mc.get('mc_expected_drawdown_95ci', 0) * 100:>7.2f}% {mc_tag:>10}"
    )


def _run_profile_wfa(
    profile: str,
    *,
    quiet: bool,
    is_days: int,
    oos_days: int,
) -> dict:
    print(f"\n{'#' * 60}\n# WFA — {profile}\n{'#' * 60}")

    df_is, point_is = _fetch_m15(IS_START, IS_END)
    is_res = _run_period(profile, "is2025", IS_START, IS_END, df_is, point_is, quiet=quiet)

    df_oos, point_oos = _fetch_m15(OOS_START, OOS_END)
    oos_res = _run_period(profile, "oos2026", OOS_START, OOS_END, df_oos, point_oos, quiet=quiet)

    wfe = validate_walk_forward(
        is_res,
        oos_res,
        is_days=is_days,
        oos_days=oos_days,
        deposit=float(cycles_core.BACKTEST_RANGE["deposit"]),
        min_wfe_pct=_MIN_WFE,
        min_oos_trades=_MIN_OOS_TRADES,
    )

    print("\n" + "=" * 78)
    print(f"{'Periodo':<30} {'Trades':>6} {'WR':>7} {'Net%':>8} {'PF':>6} {'DD%':>7} {'MC95%':>8} {'MC':>10}")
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
        f"=== WFA CYCLES GOLD ===\n"
        f"IS:  {IS_START} -> {IS_END} ({is_days}d)\n"
        f"OOS: {OOS_START} -> {OOS_END} ({oos_days}d)\n"
        f"Perfis: {', '.join(profiles)} | meta WFE >= {_MIN_WFE:.0f}%"
    )

    results = [_run_profile_wfa(p, quiet=args.quiet, is_days=is_days, oos_days=oos_days) for p in profiles]

    if len(results) == 2:
        print("\n--- COMPARATIVO WFE ---")
        for r in results:
            w = r["wfe"]
            tag = (
                "APROVADA"
                if w.get("aprovada") is True
                else ("INCONCLUSIVO" if w.get("aprovada") is None else "REPROVADA")
            )
            print(
                f"  {r['profile']:<24} WFE={w['wfe_pct']:>6.1f}%  "
                f"IS_anual={w['is_annual_pct']:+.2f}%  OOS_anual={w['oos_annual_pct']:+.2f}%  [{tag}]"
            )
        print("\n--- GOVERNANCA ---")
        print("  gold_cycles_a700: slot demo 0.5% (magic 90009) — baseline forward test.")
        v2 = next((r for r in results if r["profile"] == "gold_cycles_v2"), None)
        if v2 and v2["wfe"].get("aprovada") is True:
            print(
                "  gold_cycles_v2: WFE >= 70% — elegivel para substituir A700 na frota demo "
                "(magic 90015) apos confirmacao live."
            )
        elif v2 and v2["wfe"].get("aprovada") is None:
            print("  gold_cycles_v2: WFE inconclusivo — manter A700; continuar coleta OOS.")
        else:
            print("  gold_cycles_v2: WFE abaixo da meta — permanece no lab.")


if __name__ == "__main__":
    main()
