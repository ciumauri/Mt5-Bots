from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from backend.deps import CurrentUser, get_current_user, get_user_profile
from backend.db import get_supabase_admin
from backend.routers.accounts import _owns_account
from backend.schemas import PortfolioConfigOut, PortfolioConfigPatch
from backend.services.catalog import bot_allowed_for_plan, effective_risk_pct, get_plano
from backend.services.subscription import require_active_subscription

router = APIRouter(prefix="/accounts", tags=["portfolio"])


@router.get("/{conta_id}/portfolio", response_model=list[PortfolioConfigOut])
def get_portfolio(conta_id: UUID, user: Annotated[CurrentUser, Depends(get_current_user)]):
    _owns_account(user.user_id, conta_id)
    db = get_supabase_admin()
    res = db.table("config_portfolio").select("*").eq("conta_id", str(conta_id)).execute()
    return res.data or []


@router.patch("/{conta_id}/portfolio/{bot_slug}", response_model=PortfolioConfigOut)
def patch_portfolio(
    conta_id: UUID,
    bot_slug: str,
    body: PortfolioConfigPatch,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    profile: Annotated[dict, Depends(get_user_profile)],
):
    require_active_subscription(profile)
    _owns_account(user.user_id, conta_id)
    db = get_supabase_admin()

    plano = get_plano(profile.get("plano_id") or "basic")
    if not bot_allowed_for_plan(bot_slug, plano):
        raise HTTPException(status.HTTP_403_FORBIDDEN, f"Bot '{bot_slug}' não incluído no plano")

    bot_row = (
        db.table("bot_catalog").select("*").eq("slug", bot_slug).maybe_single().execute()
    )
    if not bot_row.data:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bot não encontrado no catálogo")

    existing = (
        db.table("config_portfolio")
        .select("*")
        .eq("conta_id", str(conta_id))
        .eq("bot_slug", bot_slug)
        .maybe_single()
        .execute()
    )
    if not existing.data:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Config não encontrada — crie a conta primeiro")

    patch = body.model_dump(exclude_none=True)
    if "risco_custom_pct" in patch and plano:
        patch["risco_custom_pct"] = effective_risk_pct(
            patch["risco_custom_pct"],
            float(bot_row.data["risk_default_pct"]),
            float(plano["risco_max_pct"]),
        )

    if not patch:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Nada para atualizar")

    res = (
        db.table("config_portfolio")
        .update(patch)
        .eq("conta_id", str(conta_id))
        .eq("bot_slug", bot_slug)
        .execute()
    )
    return res.data[0]
