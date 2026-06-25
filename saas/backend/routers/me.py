from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from backend.deps import CurrentUser, get_current_user, get_user_profile
from backend.db import get_supabase_admin
from backend.schemas import SubscriptionOut
from backend.services.catalog import get_plano

router = APIRouter(prefix="/me", tags=["me"])


@router.get("/subscription", response_model=SubscriptionOut)
def get_subscription(
    user: Annotated[CurrentUser, Depends(get_current_user)],
    profile: Annotated[dict, Depends(get_user_profile)],
):
    plano = None
    if profile.get("plano_id"):
        plano = get_plano(profile["plano_id"])
    return SubscriptionOut(
        status_assinatura=profile["status_assinatura"],
        plano_id=profile.get("plano_id"),
        plano=plano,
    )
