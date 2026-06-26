"""Telemetria Cycles GOLD v2 (90015) — pós-mercado / ad-hoc.

Cruza log de vol-guard, forward journal e MT5 para auditar a 1ª semana live.

  ./run.sh cycles_bot/monitor_cycles.py
  ./run.sh cycles_bot/monitor_cycles.py --days 7
  ./run.sh cycles_bot/monitor_cycles.py --days 7 --sync-journal
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import MetaTrader5 as mt5
import pandas as pd

from cycles_bot.volatility import LOG_PATH
from mt5_connect import connect_mt5
from portfolio.forward_journal import JOURNAL_CSV

MAGIC_V2 = 90015
MAGIC_A700 = 90009
RISK_PCT = 0.5
RISK_ALERT_PCT = 0.55

_TS_RE = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})")


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Telemetria Cycles v2 vol-guard")
    p.add_argument("--days", type=int, default=7, help="Janela de analise (dias)")
    p.add_argument("--log", dest="log_path", default=str(LOG_PATH), help="Log de telemetria")
    p.add_argument("--journal", default=str(JOURNAL_CSV), help="forward_journal.csv")
    p.add_argument("--sync-journal", action="store_true", help="Sync MT5 -> journal antes de auditar")
    return p.parse_args()


def _line_ts(line: str) -> datetime | None:
    m = _TS_RE.match(line.strip())
    if not m:
        return None
    try:
        return datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _parse_log(log_path: Path, cutoff: datetime) -> dict:
    stats = {
        "ca_built": 0,
        "setups": 0,
        "vol_rejects": 0,
        "atr_rejects": 0,
        "trades_logged": 0,
        "lines_in_window": 0,
    }
    if not log_path.exists():
        return stats

    with log_path.open(encoding="utf-8", errors="replace") as f:
        for raw in f:
            line = raw.strip()
            if not line:
                continue
            ts = _line_ts(line)
            payload = line.split("|", 1)[-1].strip() if "|" in line[:25] else line
            if ts is not None and ts < cutoff:
                continue
            if ts is not None:
                stats["lines_in_window"] += 1

            if "[CYCLES] CA " in payload or "[CYCLES] CA " in line:
                stats["ca_built"] += 1
            if "[CYCLES SETUP]" in payload or "[CYCLES SETUP]" in line:
                stats["setups"] += 1
            if "[VOL_GUARD REJECT]" in payload or "[VOL_GUARD REJECT]" in line:
                stats["vol_rejects"] += 1
            if "[ATR_CEILING REJECT]" in payload or "[ATR_CEILING REJECT]" in line:
                stats["atr_rejects"] += 1
            if "[TRADE] magic=" in payload and str(MAGIC_V2) in payload:
                stats["trades_logged"] += 1

    return stats


def _filter_journal(journal_path: Path, cutoff: datetime, magic: int) -> pd.DataFrame:
    if not journal_path.exists():
        return pd.DataFrame()
    df = pd.read_csv(journal_path)
    if df.empty or "magic" not in df.columns:
        return pd.DataFrame()
    df = df[df["magic"] == magic].copy()
    if df.empty:
        return df
    df["_entry_dt"] = pd.to_datetime(df["entry_time"], utc=True, errors="coerce")
    return df[df["_entry_dt"] >= cutoff].drop(columns=["_entry_dt"])


def _risk_usd(symbol: str, direction: str, entry: float, sl: float, volume: float) -> float | None:
    order_type = mt5.ORDER_TYPE_BUY if direction.upper() == "BUY" else mt5.ORDER_TYPE_SELL
    loss = mt5.order_calc_profit(order_type, symbol, volume, entry, sl)
    if loss is None or loss >= 0:
        return None
    return abs(loss)


def _audit_mt5_trades(rows: pd.DataFrame, balance: float) -> None:
    if rows.empty:
        print("  (nenhum trade fechado no journal para magic 90015)")
        return

    print(f"  {'entry':<20} {'dir':<5} {'vol':>5} {'profit':>9} {'exit':<8}  SL/TP / risco")
    print("  " + "-" * 78)
    for _, row in rows.iterrows():
        pos_id = int(row["position_id"])
        direction = str(row["direction"])
        entry = float(row["entry_price"])
        volume = float(row["volume"])
        profit = float(row["profit"])
        exit_type = str(row.get("exit_type", ""))
        comment = str(row.get("entry_comment", ""))[:24]

        sl, tp = None, None
        orders = mt5.history_orders_get(position=pos_id)
        if orders:
            o = sorted(orders, key=lambda x: x.time_setup)[0]
            sl, tp = float(o.sl), float(o.tp)

        risk_usd = _risk_usd(str(row["symbol"]), direction, entry, sl, volume) if sl else None
        risk_pct = (risk_usd / balance * 100) if risk_usd and balance > 0 else None

        sl_tp = ""
        if sl and tp:
            sl_tp = f"sl={sl:.2f} tp={tp:.2f}"
        if risk_pct is not None:
            sl_tp += f" | risco~{risk_pct:.2f}% (${risk_usd:.2f})"

        print(
            f"  {str(row['entry_time']):<20} {direction:<5} {volume:>5.2f} "
            f"{profit:>+9.2f} {exit_type:<8}  {comment}"
        )
        if sl_tp:
            print(f"    {sl_tp}")
        if risk_pct is not None and risk_pct > RISK_ALERT_PCT:
            print(f"    [ALERTA] Risco {risk_pct:.2f}% acima do teto {RISK_PCT}% (pos {pos_id})")


def main() -> None:
    args = _parse_args()
    cutoff = datetime.now(timezone.utc) - timedelta(days=args.days)
    log_path = Path(args.log_path)
    journal_path = Path(args.journal)

    print(f"=== TELEMETRIA CYCLES v2 (magic {MAGIC_V2}) — ultimos {args.days} dias ===")
    print(f"Desde: {cutoff.strftime('%Y-%m-%d %H:%M UTC')}")
    print(f"Log:   {log_path}")
    print(f"Journal: {journal_path}\n")

    if args.sync_journal:
        from portfolio.forward_journal import sync_journal

        print("[sync] MT5 -> forward_journal.csv ...")
        sync_journal(max(args.days, 30))
        print()

    log_stats = _parse_log(log_path, cutoff)
    total_filtered = log_stats["vol_rejects"] + log_stats["atr_rejects"]
    entry_candidates = log_stats["setups"] or (total_filtered + log_stats["trades_logged"])
    clean_rate = (total_filtered / entry_candidates * 100) if entry_candidates > 0 else 0.0

    print("[Filtros vol-guard — log]")
    if not log_path.exists():
        print(f"  [!] Log ausente: {log_path}")
        print("  Telemetria comeca apos o 1o tick live com v2 (domingo 22h XM).")
    else:
        print(f"  • Dias CA construidos ([CYCLES] CA):     {log_stats['ca_built']}")
        print(f"  • Setups de entrada ([CYCLES SETUP]):    {log_stats['setups']}")
        print(f"  • Rejeitados spike volume:               {log_stats['vol_rejects']}")
        print(f"  • Rejeitados teto ATR H1:                {log_stats['atr_rejects']}")
        print(f"  • Trades enviados ([TRADE] log):         {log_stats['trades_logged']}")
        print(f"  • Taxa de limpeza (rejeicoes/setups):    {clean_rate:.1f}%")
        print(f"  -> Fantasma A700: ~{total_filtered} entradas que o v2 bloqueou no periodo.")

    df_v2 = _filter_journal(journal_path, cutoff, MAGIC_V2)
    df_a700 = _filter_journal(journal_path, cutoff, MAGIC_A700)

    print("\n[Forward journal — magic 90015]")
    print(f"  • Trades fechados no periodo: {len(df_v2)}")
    if not df_v2.empty:
        net = float(df_v2["profit"].sum())
        exits = df_v2["exit_type"].value_counts().to_dict()
        exit_str = ", ".join(f"{k}={v}" for k, v in sorted(exits.items()))
        print(f"  • Net: {net:+.2f} | saidas: {exit_str}")

    if len(df_a700) > 0:
        print(f"\n[Legado A700 — magic 90009] {len(df_a700)} trade(s) no periodo (pre-v2)")

    connect_mt5()
    account = mt5.account_info()
    balance = float(account.balance) if account else 10_000.0

    print("\n[Auditoria MT5 — SL/TP e risco nominal]")
    _audit_mt5_trades(df_v2, balance)

    open_pos = mt5.positions_get(symbol="GOLD")
    v2_open = [p for p in (open_pos or []) if p.magic == MAGIC_V2]
    if v2_open:
        print(f"\n[Posicoes abertas v2] {len(v2_open)}")
        for p in v2_open:
            direction = "BUY" if p.type == 0 else "SELL"
            risk = _risk_usd(p.symbol, direction, p.price_open, p.sl, p.volume)
            rp = (risk / balance * 100) if risk and balance > 0 else None
            extra = f" risco~{rp:.2f}%" if rp else ""
            print(f"  ticket={p.ticket} {direction} vol={p.volume} sl={p.sl:.2f} tp={p.tp:.2f}{extra}")

    mt5.shutdown()

    print("\n--- Governanca ---")
    print(f"  Slot demo: gold_cycles_v2 @ {RISK_PCT}% | monitor semanal recomendado pos-reabertura.")
    if log_stats["setups"] == 0 and len(df_v2) == 0:
        print("  Sem setups/trades ainda — rode novamente apos 2-3 sessoes CA (01:00-02:00 XM).")


if __name__ == "__main__":
    main()
