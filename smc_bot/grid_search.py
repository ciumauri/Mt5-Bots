"""Grid search SMC Sniper M15 — EURUSD IS 2025 (27 combos).

  ./run.sh smc_bot/grid_search.py

Eixos: MIN_BODY_RATIO, MIN_FVG_PIPS, TARGET_RR.
"""

import csv
import itertools
import logging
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

SYMBOL = "EURUSD"
BODY_VALUES = (0.55, 0.60, 0.65)
FVG_VALUES = (2.0, 2.5, 3.0)
RR_VALUES = (1.8, 2.0, 2.2)

IS_RANGE = ("01.01.2025", "31.12.2025 23:59")
RESULTS_CSV = ROOT / "Reports" / "grid_search_smc_eurusd.csv"
RUN_LOG = ROOT / "Reports" / "grid_search_smc_run.log"

MIN_TRADES_TARGET = 30
MIN_WR_TARGET = 34.0
V12_NET = 71.99


def _avg_rr(stats) -> float:
    if stats.loss_trades <= 0 or stats.gross_loss == 0:
        return 0.0
    avg_win = stats.gross_profit / max(stats.profit_trades, 1)
    avg_loss = abs(stats.gross_loss) / stats.loss_trades
    return avg_win / avg_loss if avg_loss > 0 else 0.0


def _apply(body: float, fvg_pips: float, target_rr: float) -> None:
    config.MIN_BODY_RATIO = body
    config.MIN_FVG_PIPS = fvg_pips
    config.TARGET_RR = target_rr
    config.USAR_ALVO_ESTRUTURAL = False
    config.ACEITA_LONDON = True
    config.ACEITA_NY = True


def _tester_cfg(bot_name: str, start: str, end: str) -> dict:
    return {
        "bot_name": bot_name,
        "symbols": [SYMBOL],
        "timeframe": "M15",
        "start_date": start,
        "end_date": end,
        "modelling": config.BACKTEST_RANGE["modelling"],
        "leverage": config.BACKTEST_RANGE["leverage"],
        "deposit": config.BACKTEST_RANGE["deposit"],
    }


def _run(body: float, fvg_pips: float, target_rr: float, start: str, end: str) -> dict:
    from strategytester5.tester import StrategyTester

    _apply(body, fvg_pips, target_rr)
    label = f"B{body}_F{fvg_pips}_RR{target_rr}"
    tester = StrategyTester(
        tester_config=_tester_cfg(f"SMC Grid {label} IS2025", start, end),
        mt5_instance=mt5,
        logging_level=logging.CRITICAL,
    )
    engine = SMCEngine(tester.simulated_mt5, symbols=[SYMBOL])
    stats = tester.run(engine.tick)
    if stats is None:
        return {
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
            "beats_v12": False,
        }

    wr = stats.profit_trades / stats.total_trades * 100 if stats.total_trades else 0.0
    avg_rr = _avg_rr(stats)
    eligible = (
        stats.total_trades >= MIN_TRADES_TARGET
        and wr > MIN_WR_TARGET
        and stats.net_profit > 0
    )
    return {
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
        "beats_v12": stats.net_profit > V12_NET,
    }


def _log(msg: str, log_fp) -> None:
    print(msg, flush=True)
    if log_fp is not None:
        log_fp.write(msg + "\n")
        log_fp.flush()


def _write_csv(rows: list[dict]) -> None:
    if not rows:
        return
    RESULTS_CSV.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS_CSV.open("w", newline="", encoding="utf-8") as f:
        fields = list(rows[0].keys())
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def _rank_key(row: dict) -> tuple:
    eligible = 1 if row["eligible"] else 0
    return (eligible, row["net_profit"], row["total_trades"], row["win_rate_pct"])


def main() -> None:
    apply(load("core"))
    connect_mt5()

    combos = list(itertools.product(BODY_VALUES, FVG_VALUES, RR_VALUES))
    is_start, is_end = IS_RANGE

    RUN_LOG.parent.mkdir(parents=True, exist_ok=True)
    with RUN_LOG.open("w", encoding="utf-8") as log_fp:
        _log(
            f"SMC EURUSD grid | {len(combos)} combos | IS {is_start} -> {is_end}\n"
            f"Alvo: trades>={MIN_TRADES_TARGET} WR>{MIN_WR_TARGET}% net>0 | v1.2 ref=+{V12_NET:.2f}\n",
            log_fp,
        )
        t0 = time.time()
        rows: list[dict] = []

        for i, (body, fvg, rr) in enumerate(combos, 1):
            _log(f"[{i}/{len(combos)}] body={body} fvg={fvg}p RR={rr} ...", log_fp)
            row = _run(body, fvg, rr, is_start, is_end)
            rows.append(row)
            _write_csv(rows)
            flag = "OK" if row["eligible"] else "--"
            _log(
                f"    [{flag}] net={row['net_profit']:+.2f} trades={row['total_trades']} "
                f"WR={row['win_rate_pct']:.1f}% DD={row['max_dd_pct']:.2f}% "
                f"RR={row['avg_rr']:.2f}",
                log_fp,
            )

        rows.sort(key=_rank_key, reverse=True)
        eligible_rows = [r for r in rows if r["eligible"]]
        _write_csv(rows)

        elapsed = time.time() - t0
        _log(f"\nConcluido em {elapsed / 60:.1f} min. CSV: {RESULTS_CSV}\n", log_fp)
        _log(
            f"Elegiveis (trades>={MIN_TRADES_TARGET}, WR>{MIN_WR_TARGET}%, net>0): "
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
                "\nNenhum combo atingiu massa critica (30 trades + WR>34%). Use TOP 3 como guia.",
                log_fp,
            )

    mt5.shutdown()


if __name__ == "__main__":
    main()
