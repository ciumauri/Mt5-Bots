from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from backend.deps import CurrentUser, get_current_user, get_user_profile
from backend.db import get_supabase_admin
from backend.schemas import AccountCreate, AccountOut, AccountUpdate
from backend.services.subscription import require_active_subscription

router = APIRouter(prefix="/accounts", tags=["accounts"])


def _owns_account(user_id: UUID, conta_id: UUID) -> dict:
    db = get_supabase_admin()
    res = (
        db.table("contas_mt5")
        .select("*")
        .eq("id", str(conta_id))
        .eq("user_id", str(user_id))
        .maybe_single()
        .execute()
    )
    if not res.data:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conta não encontrada")
    return res.data


@router.get("", response_model=list[AccountOut])
def list_accounts(user: Annotated[CurrentUser, Depends(get_current_user)]):
    db = get_supabase_admin()
    res = db.table("contas_mt5").select("*").eq("user_id", str(user.user_id)).execute()
    return res.data or []


@router.post("", response_model=AccountOut, status_code=status.HTTP_201_CREATED)
def create_account(
    body: AccountCreate,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    profile: Annotated[dict, Depends(get_user_profile)],
):
    require_active_subscription(profile)
    db = get_supabase_admin()
    payload = {
        "user_id": str(user.user_id),
        "num_conta": body.num_conta,
        "corretora": body.corretora,
        "broker_server": body.broker_server,
        "tipo_conta": body.tipo_conta,
        "metaapi_account_id": body.metaapi_account_id,
        "metaapi_region": body.metaapi_region,
        "symbol_map": body.symbol_map,
        "connection_status": "pending" if not body.metaapi_account_id else "connected",
    }
    res = db.table("contas_mt5").insert(payload).execute()
    if not res.data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Falha ao criar conta")
    account = res.data[0]

    # Inicializa config_portfolio para bots do plano
    from backend.services.catalog import get_plano, list_bot_catalog

    plano = get_plano(profile.get("plano_id") or "basic")
    allowed = set(plano.get("bots_permitidos") or []) if plano else set()
    catalog = list_bot_catalog()
    configs = []
    for bot in catalog:
        if bot["slug"] in allowed:
            configs.append(
                {
                    "conta_id": account["id"],
                    "bot_slug": bot["slug"],
                    "is_enabled": False,
                    "risco_custom_pct": float(bot["risk_default_pct"]),
                }
            )
    if configs:
        db.table("config_portfolio").insert(configs).execute()

    return account


@router.get("/{conta_id}", response_model=AccountOut)
def get_account(conta_id: UUID, user: Annotated[CurrentUser, Depends(get_current_user)]):
    return _owns_account(user.user_id, conta_id)


@router.patch("/{conta_id}", response_model=AccountOut)
def update_account(
    conta_id: UUID,
    body: AccountUpdate,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    profile: Annotated[dict, Depends(get_user_profile)],
):
    require_active_subscription(profile)
    _owns_account(user.user_id, conta_id)
    db = get_supabase_admin()
    patch = body.model_dump(exclude_none=True)
    if not patch:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Nada para atualizar")
    res = db.table("contas_mt5").update(patch).eq("id", str(conta_id)).execute()
    return res.data[0]
