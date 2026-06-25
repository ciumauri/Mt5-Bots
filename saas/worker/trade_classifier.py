"""Classificação de saídas — portado de portfolio/forward_journal.py."""

from __future__ import annotations

from datetime import datetime, timezone

PROBE_MAGIC = 90999


def classify_exit(magic: int, out_deal, bot_slug: str = "") -> str:
    if magic == PROBE_MAGIC:
        return "PROBE"
    comment = (getattr(out_deal, "comment", None) or "").lower()
    reason = getattr(out_deal, "reason", 0)
    if reason == 4 or "[sl" in comment:
        return "SL"
    if reason == 5 or "[tp" in comment:
        return "TP"
    if bot_slug == "orb_us30" or magic == 90005:
        ts = datetime.fromtimestamp(out_deal.time, tz=timezone.utc)
        if ts.hour == 23 and ts.minute < 10 and reason == 3:
            return "EOD"
    if reason == 3:
        return "EXPERT"
    return "OTHER"


def pair_trades(deals, *, magic_to_slug: dict[int, str] | None = None) -> list[dict]:
    """Agrupa deals IN/OUT em trades fechados."""
    magic_to_slug = magic_to_slug or {}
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
        bot_slug = magic_to_slug.get(magic, "unknown")
        direction = "BUY" if d_in.type == 0 else "SELL"
        exit_type = classify_exit(magic, d_out, bot_slug)
        profit = float(d_out.profit) + float(d_in.profit or 0)

        rows.append(
            {
                "ticket_mt5": int(d_out.ticket),
                "position_id": pos_id,
                "bot_slug": bot_slug,
                "ativo": d_in.symbol,
                "direcao": direction,
                "magic_number": magic,
                "volume": float(d_in.volume),
                "pnl_financeiro": round(profit, 2),
                "tempo_fechamento": datetime.fromtimestamp(d_out.time, tz=timezone.utc).isoformat(),
                "exit_type": exit_type,
                "tenant_sync_id": f"{pos_id}-{d_out.ticket}",
            }
        )
    return rows
