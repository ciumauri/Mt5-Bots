"""Cap. 09 DQ — journal de forward test (deals MT5 -> CSV auditavel).

Classifica saidas: TP, SL, EOD (ORB 23h), PROBE, OTHER.

  ./run.sh portfolio/forward_journal.py              # sync ultimos 30 dias
  ./run.sh portfolio/forward_journal.py --days 7     # janela custom
  ./run.sh portfolio/forward_journal.py --print      # so imprime, nao grava
"""

from __future__ import annotations

import argparse
import csv
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import MetaTrader5 as mt5

from mt5_connect import connect_mt5
from portfolio import sniper_locked

JOURNAL_CSV = ROOT / "Reports" / "forward_journal.csv"
PROBE_MAGIC = 90999

MAGIC_MAP: dict[int, tuple[str, str]] = {
    90002: ("didi", "EURUSD"),
    90003: ("didi", "AUDUSD"),
    90004: ("breakout", "GOLD"),
    90016: ("breakout_lab", "GOLD"),
    90005: ("orb", "US30Cash"),  # legado anti-whip / trend_h1
    90019: ("orb", "US30Cash"),  # confirm2 live
    90008: ("cycles", "GOLD"),
    90009: ("cycles", "GOLD"),  # legado A700 (pre-v2)
    90015: ("cycles_v2", "GOLD"),
    90011: ("smc", "USDJPY"),
    90012: ("smc_lab", "USDJPY"),
    90017: ("momentum", "MULTI"),
    90018: ("ha_trend", "US30Cash"),
    PROBE_MAGIC: ("probe", "TEST"),
}


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Forward journal Cap.09")
    p.add_argument("--days", type=int, default=30, help="Janela de historico (dias)")
    p.add_argument("--print", dest="print_only", action="store_true", help="So exibe, nao grava CSV")
    return p.parse_args()


def _classify_exit(magic: int, out_deal, in_deal) -> str:
    if magic == PROBE_MAGIC:
        return "PROBE"
    comment = (out_deal.comment or "").lower()
    if out_deal.reason == 4 or "[sl" in comment:
        return "SL"
    if out_deal.reason == 5 or "[tp" in comment:
        return "TP"
    if magic in (90005, 90019):
        ts = datetime.fromtimestamp(out_deal.time, tz=timezone.utc)
        if ts.hour == 23 and ts.minute < 10 and out_deal.reason == 3:
            return "EOD"
    if out_deal.reason == 3:
        return "EXPERT"
    return "OTHER"


def _pair_trades(deals) -> list[dict]:
    by_pos: dict[int, list] = {}
    for d in deals:
        if d.type not in (0, 1):
            continue
        by_pos.setdefault(d.position_id, []).append(d)

    rows = []
    for pos_id, group in sorted(by_pos.items(), key=lambda x: min(g.time for g in x[1])):
        group = sorted(group, key=lambda d: d.time)
        ins = [d for d in group if d.entry == 0]
        outs = [d for d in group if d.entry == 1]
        if not ins or not outs:
            continue

        d_in = ins[0]
        d_out = outs[-1]
        magic = int(d_in.magic)
        bot, default_sym = MAGIC_MAP.get(magic, ("unknown", d_in.symbol))
        direction = "BUY" if d_in.type == 0 else "SELL"
        exit_type = _classify_exit(magic, d_out, d_in)
        # custo de carrego entra no resultado: posicao de acao segurada por meses
        # paga swap diario que nao aparece em deal.profit
        gross = sum(d.profit for d in group)
        swap = sum(d.swap for d in group)
        commission = sum(d.commission for d in group)

        rows.append(
            {
                "position_id": pos_id,
                "bot": bot,
                "symbol": d_in.symbol,
                "magic": magic,
                "direction": direction,
                "volume": d_in.volume,
                "entry_time": datetime.fromtimestamp(d_in.time, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                "entry_price": d_in.price,
                "exit_time": datetime.fromtimestamp(d_out.time, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                "exit_price": d_out.price,
                "profit": round(gross + swap + commission, 2),
                "gross_profit": round(gross, 2),
                "swap": round(swap, 2),
                "commission": round(commission, 2),
                "exit_type": exit_type,
                "entry_comment": (d_in.comment or "").strip(),
                "exit_comment": (d_out.comment or "").strip(),
                "synced_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
    return rows


def sync_journal(days: int = 30, *, print_only: bool = False) -> list[dict]:
    connect_mt5()
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=days)
    deals = mt5.history_deals_get(start, now)
    if deals is None:
        mt5.shutdown()
        raise RuntimeError(f"history_deals_get falhou: {mt5.last_error()}")

    rows = _pair_trades(deals)
    mt5.shutdown()

    if print_only:
        return rows

    JOURNAL_CSV.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "position_id", "bot", "symbol", "magic", "direction", "volume",
        "entry_time", "entry_price", "exit_time", "exit_price",
        "profit", "gross_profit", "swap", "commission",
        "exit_type", "entry_comment", "exit_comment", "synced_at",
    ]
    with JOURNAL_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    return rows


def _print_summary(rows: list[dict]) -> None:
    print(f"\n=== FORWARD JOURNAL (Cap.09) — {len(rows)} trade(s) fechado(s) ===")
    if not rows:
        print("Nenhum trade fechado no periodo.")
        return

    print(f"CSV: {JOURNAL_CSV}\n")
    print(f"{'entry':<20} {'bot':<10} {'symbol':<10} {'dir':<5} {'profit':>9} {'exit':<8} comment")
    print("-" * 90)
    for r in rows:
        print(
            f"{r['entry_time']:<20} {r['bot']:<10} {r['symbol']:<10} {r['direction']:<5} "
            f"{r['profit']:>+9.2f} {r['exit_type']:<8} {r['entry_comment'][:30]}"
        )

    by_bot: dict[str, list] = {}
    for r in rows:
        by_bot.setdefault(r["bot"], []).append(r)
    print("\n--- Por bot ---")
    for bot, trades in sorted(by_bot.items()):
        net = sum(t["profit"] for t in trades)
        swap = sum(t["swap"] for t in trades)
        exits = {}
        for t in trades:
            exits[t["exit_type"]] = exits.get(t["exit_type"], 0) + 1
        exit_str = ", ".join(f"{k}={v}" for k, v in sorted(exits.items()))
        swap_str = f" swap={swap:+.2f}" if abs(swap) >= 0.01 else ""
        print(f"  {bot}: {len(trades)} trades net={net:+.2f}{swap_str} [{exit_str}]")

    total = sum(t["profit"] for t in rows)
    total_swap = sum(t["swap"] for t in rows)
    print(f"\nNet frota: {total:+.2f} (swap incluso: {total_swap:+.2f})")

    print(f"\nFrota locked: {len(sniper_locked.SNIPERS)} snipers | probe magic={PROBE_MAGIC}")


def main() -> None:
    args = _parse_args()
    rows = sync_journal(args.days, print_only=args.print_only)
    _print_summary(rows)


if __name__ == "__main__":
    main()
