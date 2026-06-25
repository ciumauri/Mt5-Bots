"""Governança no worker — bloqueio por assinatura."""

from __future__ import annotations

import logging

from backend.db import get_supabase_admin

logger = logging.getLogger(__name__)


def enforce_subscription_gates() -> int:
    """Desativa contas de usuários com assinatura atrasada/cancelada. Retorna qtd afetada."""
    db = get_supabase_admin()
    res = (
        db.table("profiles")
        .select("id, status_assinatura")
        .in_("status_assinatura", ["atrasado", "cancelado"])
        .execute()
    )
    count = 0
    for profile in res.data or []:
        accounts = (
            db.table("contas_mt5")
            .select("id, is_active")
            .eq("user_id", profile["id"])
            .eq("is_active", True)
            .execute()
        )
        for acc in accounts.data or []:
            db.table("contas_mt5").update({"is_active": False}).eq("id", acc["id"]).execute()
            db.table("config_portfolio").update({"is_enabled": False}).eq("conta_id", acc["id"]).execute()
            count += 1
            logger.warning(
                "Conta %s desativada — assinatura %s",
                acc["id"],
                profile["status_assinatura"],
            )
    return count
