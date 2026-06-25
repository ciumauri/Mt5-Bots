"""Dependências FastAPI — autenticação Supabase JWT."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from backend.config import get_settings
from backend.db import get_supabase_admin

security = HTTPBearer(auto_error=False)


class CurrentUser:
    def __init__(self, user_id: UUID, email: str):
        self.user_id = user_id
        self.email = email


async def get_current_user(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
) -> CurrentUser:
    if creds is None or not creds.credentials:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token ausente")

    settings = get_settings()
    secret = settings.supabase_jwt_secret
    if not secret:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "JWT secret não configurado")

    try:
        payload = jwt.decode(
            creds.credentials,
            secret,
            algorithms=["HS256"],
            audience="authenticated",
        )
        sub = payload.get("sub")
        email = payload.get("email", "")
        if not sub:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token inválido")
        return CurrentUser(user_id=UUID(sub), email=email)
    except JWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, f"Token inválido: {exc}") from exc


async def get_user_profile(user: Annotated[CurrentUser, Depends(get_current_user)]) -> dict:
    db = get_supabase_admin()
    row = db.table("profiles").select("*").eq("id", str(user.user_id)).maybe_single().execute()
    if not row.data:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Perfil não encontrado")
    return row.data
