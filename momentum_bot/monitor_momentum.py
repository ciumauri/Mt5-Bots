"""Telemetria Momentum XM (90017) — forward demo vs sinal / live_state.

  ./run.sh momentum_bot/monitor_momentum.py
  ./run.sh momentum_bot/monitor_momentum.py --days 30 --sync-journal
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import MetaTrader5 as mt5
import pandas as pd

from mt5_connect import connect_mt5
from momentum_bot import config
from momentum_bot.profiles import apply, load
from portfolio.forward_journal import JOURNAL_CSV, sync_journal

MAGIC = 90017


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Monitor forward Momentum XM")
    p.add_argument("--days", type=int, default=30)
    p.add_argument("--profile", default="xm_broad")
    p.add_argument("--journal", default=str(JOURNAL_CSV))
    p.add_argument("--sync-journal", action="store_true")
    return p.parse_args()


def _load_signal_json() -> dict | None:
    matches = sorted(config.REPORTS_DIR.glob("momentum_mt5_signal_*.json"))
    path = matches[-1] if matches else None
    if not path or not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _load_live_state() -> dict | None:
    path = config.DATA_DIR / "live_state.json"
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def _filter_journal(journal_path: Path, cutoff: datetime) -> pd.DataFrame:
    if not journal_path.is_file():
        return pd.DataFrame()
    df = pd.read_csv(journal_path)
    df = df[df["magic"] == MAGIC].copy()
    if df.empty:
        return df
    df["_dt"] = pd.to_datetime(df["entry_time"], utc=True)
    return df[df["_dt"] >= cutoff].sort_values("entry_time")


def _open_positions() -> tuple[list, float]:
    connect_mt5()
    out = []
    for p in mt5.positions_get() or []:
        if int(p.magic) == MAGIC:
            out.append(p)
    account = mt5.account_info()
    balance = float(account.balance) if account else 10_000.0
    mt5.shutdown()
    return out, balance


def main() -> None:
    args = _parse_args()
    apply(load(args.profile))
    cutoff = datetime.now(timezone.utc) - timedelta(days=args.days)
    journal_path = Path(args.journal)

    print(f"=== MONITOR MOMENTUM XM (magic {MAGIC}) — ultimos {args.days} dias ===\n")

    if args.sync_journal:
        print("[sync] MT5 -> forward_journal.csv ...")
        sync_journal(max(args.days, 30))
        print()

    signal = _load_signal_json()
    live = _load_live_state()
    targets: list[str] = []

    if live and live.get("targets"):
        targets = list(live["targets"])
        print("[Live state]")
        print(f"  ultimo rebalance: {live.get('last_rebalance_date', '—')}")
        print(f"  sinal mes:        {live.get('signal_month_end', '—')}")
        print(f"  top-{len(targets)}:           {', '.join(targets)}")
    elif signal:
        targets = [
            x["symbol"] if isinstance(x, dict) else x for x in signal.get("comprar", [])
        ]
        print("[Sinal cache]")
        print(f"  perfil:     {signal.get('profile')}")
        print(f"  rebalance:  {signal.get('suggested_rebalance')} ({signal.get('rebalance_note')})")
        print(f"  top-{signal.get('top_n')}:      {', '.join(targets)}")
    else:
        print("[!] Sem live_state.json nem momentum_mt5_signal_*.json")
        print("    Rode ./run_momentum_mt5.sh ou deixe live_portfolio.py rodando.")

    df = _filter_journal(journal_path, cutoff)
    print(f"\n[Forward journal magic {MAGIC}]")
    print(f"  trades fechados: {len(df)}")
    if not df.empty:
        net = float(df["profit"].sum())
        by_sym = df.groupby("symbol")["profit"].sum().sort_values(ascending=False)
        exits = df["exit_type"].value_counts().to_dict()
        print(f"  net: {net:+.2f} | saidas: {exits}")
        print("  por simbolo:")
        for sym, pnl in by_sym.head(10).items():
            print(f"    {sym}: {pnl:+.2f}")

    positions, balance = _open_positions()
    print(f"\n[Posicoes abertas] {len(positions)} (saldo ${balance:,.0f})")
    held = {p.symbol for p in positions}
    if targets:
        missing = [s for s in targets if s not in held]
        extra = [s for s in held if s not in targets]
        if missing:
            print(f"  [!] Alvo sem posicao: {', '.join(missing)}")
        if extra:
            print(f"  [!] Posicao fora do top-N: {', '.join(extra)}")
    for p in positions:
        side = "BUY" if p.type == 0 else "SELL"
        print(f"  {p.symbol} {side} vol={p.volume} profit={p.profit:+.2f} comment={p.comment[:40]}")

    print("\n--- Checklist forward ---")
    print("  1. live_portfolio.py rodando (MomentumEngine magic 90017)")
    print("  2. ./run_momentum_mt5.sh --cache-only apos fechamento mensal (telemetria)")
    print("  3. ./run.sh portfolio/forward_journal.py --days 30")
    print("  4. ./run.sh portfolio/dq_governance.py --sync-journal")


if __name__ == "__main__":
    main()
