"""Processamento de eventos de billing — Stripe/Asaas."""

from __future__ import annotations

from datetime import datetime, timezone

from backend.db import get_supabase_admin

_STATUS_MAP = {
    "subscription.created": "ativo",
    "subscription.renewed": "ativo",
    "payment.succeeded": "ativo",
    "invoice.paid": "ativo",
    "subscription.past_due": "atrasado",
    "payment.failed": "atrasado",
    "subscription.canceled": "cancelado",
    "subscription.deleted": "cancelado",
    "PAYMENT_RECEIVED": "ativo",
    "PAYMENT_OVERDUE": "atrasado",
    "SUBSCRIPTION_DELETED": "cancelado",
}


def process_billing_event(
    *,
    provider: str,
    external_id: str,
    event_type: str,
    user_id: str | None,
    payload: dict,
) -> dict:
    db = get_supabase_admin()

    existing = (
        db.table("billing_events")
        .select("id")
        .eq("provider", provider)
        .eq("external_id", external_id)
        .maybe_single()
        .execute()
    )
    if existing.data:
        return {"status": "duplicate", "external_id": external_id}

    db.table("billing_events").insert(
        {
            "provider": provider,
            "external_id": external_id,
            "event_type": event_type,
            "user_id": user_id,
            "payload_json": payload,
        }
    ).execute()

    new_status = _STATUS_MAP.get(event_type)
    if new_status and user_id:
        db.table("profiles").update({"status_assinatura": new_status}).eq("id", user_id).execute()

        if new_status in ("atrasado", "cancelado"):
            _disable_user_accounts(user_id)

    db.table("billing_events").update(
        {"processed_at": datetime.now(timezone.utc).isoformat()}
    ).eq("provider", provider).eq("external_id", external_id).execute()

    return {"status": "processed", "subscription_status": new_status}


def _disable_user_accounts(user_id: str) -> None:
    """Desliga contas e bots quando assinatura expira."""
    db = get_supabase_admin()
    accounts = db.table("contas_mt5").select("id").eq("user_id", user_id).execute()
    for acc in accounts.data or []:
        db.table("contas_mt5").update({"is_active": False}).eq("id", acc["id"]).execute()
        db.table("config_portfolio").update({"is_enabled": False}).eq("conta_id", acc["id"]).execute()
