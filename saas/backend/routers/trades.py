from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from backend.deps import CurrentUser, get_current_user
from backend.db import get_supabase_admin
from backend.routers.accounts import _owns_account
from backend.schemas import TradeOut

router = APIRouter(prefix="/accounts", tags=["trades"])


@router.get("/{conta_id}/trades", response_model=list[TradeOut])
def list_trades(
    conta_id: UUID,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    limit: int = Query(100, le=500),
):
    _owns_account(user.user_id, conta_id)
    db = get_supabase_admin()
    res = (
        db.table("registro_trades_live")
        .select("*")
        .eq("conta_id", str(conta_id))
        .order("tempo_fechamento", desc=True)
        .limit(limit)
        .execute()
    )
    return res.data or []
