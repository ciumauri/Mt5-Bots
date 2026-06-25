from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from backend.deps import CurrentUser, get_current_user, get_user_profile
from backend.db import get_supabase_admin
from backend.schemas import BotCatalogOut
from backend.services.catalog import list_bot_catalog

router = APIRouter(prefix="/bots", tags=["bots"])


@router.get("/catalog", response_model=list[BotCatalogOut])
def get_catalog(_user: Annotated[CurrentUser, Depends(get_current_user)]):
    return list_bot_catalog()
