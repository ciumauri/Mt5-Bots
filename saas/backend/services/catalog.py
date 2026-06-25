"""Serviços de catálogo e assinatura."""

from __future__ import annotations

from backend.config import get_settings
from backend.db import get_supabase_admin


def list_bot_catalog() -> list[dict]:
    db = get_supabase_admin()
    res = db.table("bot_catalog").select("*").eq("is_active", True).execute()
    return res.data or []


def get_plano(plano_id: str) -> dict | None:
    db = get_supabase_admin()
    res = db.table("planos").select("*").eq("id", plano_id).maybe_single().execute()
    return res.data


def subscription_is_active(profile: dict) -> bool:
    settings = get_settings()
    if settings.dev_subscription_active:
        return True
    return profile.get("status_assinatura") == "ativo"


def bot_allowed_for_plan(bot_slug: str, plano: dict | None) -> bool:
    if not plano:
        return False
    allowed = plano.get("bots_permitidos") or []
    return bot_slug in allowed


def effective_risk_pct(
    risco_custom: float | None,
    bot_default: float,
    plano_max: float,
) -> float:
    base = risco_custom if risco_custom is not None else bot_default
    return min(float(base), float(plano_max), float(bot_default))


def magic_for_account(account_id: str, magic_base: int) -> int:
    """Deriva magic único por conta + bot base (evita colisão multi-tenant)."""
    suffix = int(account_id.replace("-", "")[:6], 16) % 1000
    return magic_base + suffix
