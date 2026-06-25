"""Sync deals MT5/MetaApi → registro_trades_live no Supabase."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backend.db import get_supabase_admin
from worker.trade_classifier import pair_trades


def sync_trades_for_account(
    account: dict,
    terminal,
    *,
    magic_to_slug: dict[int, str],
    days: int = 30,
    deposit: float = 10_000.0,
) -> int:
    """Retorna número de trades inseridos."""
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=days)
    deals = terminal.history_deals_get(start, now)
    if not deals:
        return 0

    rows = pair_trades(deals, magic_to_slug=magic_to_slug)
    if not rows:
        return 0

    db = get_supabase_admin()
    inserted = 0
    for r in rows:
        pnl_pct = (r["pnl_financeiro"] / deposit) if deposit else 0.0
        payload = {
            "conta_id": account["id"],
            "ticket_mt5": r["ticket_mt5"],
            "bot_slug": r["bot_slug"],
            "ativo": r["ativo"],
            "direcao": r["direcao"],
            "magic_number": r["magic_number"],
            "volume": r["volume"],
            "pnl_financeiro": r["pnl_financeiro"],
            "pnl_percentual": round(pnl_pct, 6),
            "exit_type": r["exit_type"],
            "tempo_fechamento": r["tempo_fechamento"],
            "tenant_sync_id": r["tenant_sync_id"],
        }
        try:
            db.table("registro_trades_live").upsert(
                payload,
                on_conflict="conta_id,ticket_mt5",
            ).execute()
            inserted += 1
        except Exception:
            pass
    return inserted
