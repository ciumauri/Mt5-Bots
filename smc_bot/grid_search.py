"""Grid search SMC Sniper M15 — parametrizavel por perfil (IS 2025).

  ./run.sh smc_bot/grid_search.py
  ./run.sh smc_bot/grid_search.py gold_exploratory
  ./run.sh smc_bot/grid_search.py usdjpy_exploratory
  ./run.sh smc_bot/grid_search.py us30_exploratory

Eixos definidos em GRID_AXES de cada perfil (escala via POINT do ativo).
"""

import csv
import itertools
import logging
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import MetaTrader5 as mt5

from mt5_connect import connect_mt5
from smc_bot import config
from smc_bot.engine import SMCEngine
from smc_bot.profiles import apply, load

IS_RANGE = ("01.01.2025", "31.12.2025 23:59")

VALID_PROFILES = (
    "core",
    "eurusd_locked",
    "gold_exploratory",
    "us30_exploratory",
    "usdjpy_exploratory",
    "gbpusd_exploratory",
    "audusd_exploratory",
)


def _resolve_profile() -> str:
    profile = (
        sys.argv[1]
        if len(sys.argv) > 1
        else os.getenv("SMC_GRID_PROFILE", "core")
    ).lower().replace(".py", "")
    if profile not in VALID_PROFILES:
        raise SystemExit(f"Perfil invalido: {profile!r}. Use: {', '.join(VALID_PROFILES)}")
    return profile


def _paths(slug: str) -> tuple[Path, Path]:
    reports = ROOT / "Reports"
    return (
        reports / f"grid_search_smc_{slug}.csv",
        reports / f"grid_search_smc_{slug}_run.log",
    )


def _avg_rr(stats) -> float:
    if stats.loss_trades <= 0 or stats.gross_loss == 0:
        return 0.0
    avg_win = stats.gross_profit / max(stats.profit_trades, 1)
    avg_loss = abs(stats.gross_loss) / stats.loss_trades
    return avg_win / avg_loss if avg_loss > 0 else 0.0


def _apply_combo(body: float, fvg_pips: float, target_rr: float) -> None:
    config.MIN_BODY_RATIO = body
    config.MIN_FVG_PIPS = fvg_pips
    config.TARGET_RR = target_rr
    config.USAR_ALVO_ESTRUTURAL = False


def _tester_cfg(symbol: str, bot_name: str, start: str, end: str) -> dict:
    return {
        "bot_name": bot_name,
        "symbols": [symbol],
        "timeframe": "M15",
        "start_date": start,
        "end_date": end,
        "modelling": config.BACKTEST_RANGE["modelling"],
        "leverage": config.BACKTEST_RANGE["leverage"],
        "deposit": config.BACKTEST_RANGE["deposit"],
    }


def _run(
    symbol: str,
    body: float,
    fvg_pips: float,
    target_rr: float,
    start: str,
    end: str,
    *,
    min_trades: int,
    min_wr: float,
    baseline_net: float,
) -> dict:
    from strategytester5.tester import StrategyTester

    _apply_combo(body, fvg_pips, target_rr)
    label = f"B{body}_F{fvg_pips}_RR{target_rr}"
    tester = StrategyTester(
        tester_config=_tester_cfg(symbol, f"SMC Grid {symbol} {label} IS2025", start, end),
        mt5_instance=mt5,
        logging_level=logging.CRITICAL,
    )
    engine = SMCEngine(tester.simulated_mt5, symbols=[symbol])
    stats = tester.run(engine.tick)
    if stats is None:
        return {
            "profile": config.BOT_VERSION,
            "symbol": symbol,
            "min_body_ratio": body,
            "min_fvg_pips": fvg_pips,
            "target_rr": target_rr,
            "net_profit": 0.0,
            "profit_factor": 0.0,
            "total_trades": 0,
            "win_rate_pct": 0.0,
            "max_dd_pct": 0.0,
            "avg_rr": 0.0,
            "eligible": False,
            "beats_baseline": False,
        }

    wr = stats.profit_trades / stats.total_trades * 100 if stats.total_trades else 0.0
    avg_rr = _avg_rr(stats)
    eligible = stats.total_trades >= min_trades and wr > min_wr and stats.net_profit > 0
    return {
        "profile": config.BOT_VERSION,
        "symbol": symbol,
        "min_body_ratio": body,
        "min_fvg_pips": fvg_pips,
        "target_rr": target_rr,
        "net_profit": round(stats.net_profit, 2),
        "profit_factor": round(stats.profit_factor, 2),
        "total_trades": stats.total_trades,
        "win_rate_pct": round(wr, 2),
        "max_dd_pct": round(stats.balance_drawdown_relative, 2),
        "avg_rr": round(avg_rr, 2),
        "eligible": eligible,
        "beats_baseline": stats.net_profit > baseline_net,
    }


def _log(msg: str, log_fp) -> None:
    print(msg, flush=True)
    if log_fp is not None:
        log_fp.write(msg + "\n")
        log_fp.flush()


def _write_csv(rows: list[dict], csv_path: Path) -> None:
    if not rows:
        return
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        fields = list(rows[0].keys())
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def _rank_key(row: dict) -> tuple:
    eligible = 1 if row["eligible"] else 0
    return (eligible, row["net_profit"], -row["max_dd_pct"], row["total_trades"], row["win_rate_pct"])


def main() -> None:
    profile_name = _resolve_profile()
    apply(load(profile_name))

    axes = getattr(config, "GRID_AXES", None)
    if not axes:
        raise SystemExit(f"Perfil {profile_name!r} nao define GRID_AXES.")

    body_values = axes["body"]
    fvg_values = axes["fvg"]
    rr_values = axes["rr"]
    baseline_net = float(getattr(config, "GRID_BASELINE_NET", 0.0))
    min_trades = int(getattr(config, "GRID_MIN_TRADES", 30))
    min_wr = float(getattr(config, "GRID_MIN_WR", 34.0))
    slug = getattr(config, "GRID_SLUG", profile_name.replace("_exploratory", ""))
    symbol = config.SYMBOL
    point = float(getattr(config, "POINT", 0.00001))

    results_csv, run_log = _paths(slug)
    combos = list(itertools.product(body_values, fvg_values, rr_values))
    is_start, is_end = IS_RANGE

    connect_mt5()

    run_log.parent.mkdir(parents=True, exist_ok=True)
    with run_log.open("w", encoding="utf-8") as log_fp:
        _log(
            f"SMC grid [{profile_name}] {symbol} | POINT={point} | {len(combos)} combos | "
            f"IS {is_start} -> {is_end}\n"
            f"Eixos body={body_values} fvg={fvg_values} rr={rr_values}\n"
            f"Killzones Londres={'ON' if config.ACEITA_LONDON else 'OFF'} "
            f"NY={'ON' if config.ACEITA_NY else 'OFF'}\n"
            f"Alvo: trades>={min_trades} WR>{min_wr}% net>0 | baseline ref=+{baseline_net:.2f}\n",
            log_fp,
        )
        t0 = time.time()
        rows: list[dict] = []

        for i, (body, fvg, rr) in enumerate(combos, 1):
            _log(f"[{i}/{len(combos)}] body={body} fvg={fvg}p RR={rr} ...", log_fp)
            row = _run(
                symbol,
                body,
                fvg,
                rr,
                is_start,
                is_end,
                min_trades=min_trades,
                min_wr=min_wr,
                baseline_net=baseline_net,
            )
            rows.append(row)
            _write_csv(rows, results_csv)
            flag = "OK" if row["eligible"] else "--"
            _log(
                f"    [{flag}] net={row['net_profit']:+.2f} trades={row['total_trades']} "
                f"WR={row['win_rate_pct']:.1f}% DD={row['max_dd_pct']:.2f}% "
                f"RR={row['avg_rr']:.2f}",
                log_fp,
            )

        rows.sort(key=_rank_key, reverse=True)
        eligible_rows = [r for r in rows if r["eligible"]]
        _write_csv(rows, results_csv)

        elapsed = time.time() - t0
        _log(f"\nConcluido em {elapsed / 60:.1f} min. CSV: {results_csv}\n", log_fp)
        _log(
            f"Elegiveis (trades>={min_trades}, WR>{min_wr}%, net>0): "
            f"{len(eligible_rows)}/{len(rows)}\n",
            log_fp,
        )

        top_pool = eligible_rows if eligible_rows else rows
        _log("TOP 3:\n", log_fp)
        for n, r in enumerate(top_pool[:3], 1):
            _log(
                f"  #{n} body={r['min_body_ratio']} fvg={r['min_fvg_pips']}p RR={r['target_rr']} | "
                f"net={r['net_profit']:+.2f} trades={r['total_trades']} WR={r['win_rate_pct']:.1f}% "
                f"DD={r['max_dd_pct']:.2f}% RR={r['avg_rr']:.2f} "
                f"{'[ELEGIVEL]' if r['eligible'] else ''}",
                log_fp,
            )

        if eligible_rows:
            best = eligible_rows[0]
            _log(
                "\nMELHOR ELEGIVEL:\n"
                f"  MIN_BODY_RATIO={best['min_body_ratio']}\n"
                f"  MIN_FVG_PIPS={best['min_fvg_pips']}\n"
                f"  TARGET_RR={best['target_rr']}\n"
                f"  net={best['net_profit']:+.2f} trades={best['total_trades']} "
                f"WR={best['win_rate_pct']:.1f}% DD={best['max_dd_pct']:.2f}%",
                log_fp,
            )
        else:
            _log(
                f"\nNenhum combo atingiu massa critica ({min_trades} trades + WR>{min_wr}%). "
                "Use TOP 3 como guia.",
                log_fp,
            )

    mt5.shutdown()


if __name__ == "__main__":
    main()
