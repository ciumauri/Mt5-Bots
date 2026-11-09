"""Aderencia Cycles GOLD: simulador vs forward real, no mesmo periodo.

O backtest e o live so sao comparaveis na janela em que o bot esteve no ar.

  ./run.sh cycles_bot/check_aderencia.py
  ./run.sh cycles_bot/check_aderencia.py --from 01.06.2026 --to 07.11.2026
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
from cycles_bot.simulator import simulate_dataframe
from mt5_connect import connect_mt5

SYMBOL = "GOLD"
MAGIC = 90015
JOURNAL = ROOT / "Reports" / "forward_journal.csv"


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Aderencia simulador vs forward — Cycles")
    p.add_argument("--profile", default="gold_cycles_v2")
    p.add_argument("--from", dest="start", default="01.06.2026")
    p.add_argument("--to", dest="end", default="07.11.2026")
    p.add_argument("--be", type=float, default=None, help="BE_RATIO (default: off)")
    p.add_argument("--spread", type=float, default=None, help="Spread em preco (default: do book)")
    p.add_argument("--risk", type=float, default=0.5, help="Risco %% do live (default 0.5)")
    return p.parse_args()


def _parse_date(s: str) -> datetime:
    for fmt in ("%d.%m.%Y %H:%M", "%d.%m.%Y"):
        try:
            return datetime.strptime(s.strip(), fmt)
        except ValueError:
            continue
    raise ValueError(s)


def _stats(pnl: pd.Series) -> dict:
    wins, losses = pnl[pnl > 0], pnl[pnl < 0]
    return {
        "trades": len(pnl),
        "net": round(pnl.sum(), 2),
        "wr": round((pnl > 0).mean() * 100, 1) if len(pnl) else 0.0,
        "pf": round(wins.sum() / abs(losses.sum()), 2) if losses.sum() else 0.0,
        "ganho_med": round(wins.mean(), 2) if len(wins) else 0.0,
        "perda_med": round(losses.mean(), 2) if len(losses) else 0.0,
    }


def main() -> None:
    args = _parse_args()
    apply(load(args.profile))

    connect_mt5()
    mt5.symbol_select(SYMBOL, True)
    point = float(mt5.symbol_info(SYMBOL).point)
    tick = mt5.symbol_info_tick(SYMBOL)
    spread = args.spread if args.spread is not None else float(tick.ask - tick.bid)
    rates = mt5.copy_rates_range(
        SYMBOL, config.TIMEFRAME, _parse_date(args.start), _parse_date(args.end)
    )
    mt5.shutdown()
    if rates is None or len(rates) == 0:
        raise SystemExit("Sem barras no periodo")

    trades, _ = simulate_dataframe(
        pd.DataFrame(rates),
        point=point,
        deposit=float(config.BACKTEST_RANGE["deposit"]),
        be_ratio=args.be,
        spread=spread,
        risk_percent=args.risk,
    )
    sim = _stats(pd.Series([t.pnl_usd for t in trades]))

    df = pd.read_csv(JOURNAL)
    df = df[df.magic == MAGIC].copy()
    df["entry_time"] = pd.to_datetime(df.entry_time)
    lo, hi = pd.Timestamp(_parse_date(args.start)), pd.Timestamp(_parse_date(args.end))
    df = df[(df.entry_time >= lo) & (df.entry_time <= hi)]
    fwd = _stats(df.profit)

    be_txt = "off" if args.be is None else f"{args.be:.2f}"
    print(
        f"\n=== ADERENCIA CYCLES {SYMBOL} (magic {MAGIC}) ===\n"
        f"{args.start} -> {args.end} | perfil={args.profile} | BE={be_txt} | "
        f"spread=${spread:.2f} | risco={args.risk}%\n"
    )
    print(f"{'metrica':<12} {'simulador':>12} {'forward':>12} {'gap':>12}")
    print("-" * 50)
    for key, label in [
        ("trades", "trades"),
        ("net", "net USD"),
        ("wr", "acerto %"),
        ("pf", "profit factor"),
        ("ganho_med", "ganho medio"),
        ("perda_med", "perda media"),
    ]:
        s, f = sim[key], fwd[key]
        gap = s - f
        print(f"{label:<12} {s:>12.2f} {f:>12.2f} {gap:>+12.2f}")

    print()
    if fwd["trades"] == 0:
        print("[!] Sem trades no journal para o periodo — rode o forward_journal antes.")
    elif sim["net"] > 0 and fwd["net"] < 0:
        print("[ALERTA] Simulador lucrativo e forward negativo — aderencia reprovada.")
    elif abs(sim["wr"] - fwd["wr"]) > 10:
        print("[ALERTA] Acerto diverge mais de 10 p.p. entre simulador e live.")
    else:
        print("[OK] Simulador e forward na mesma ordem de grandeza.")


if __name__ == "__main__":
    main()
