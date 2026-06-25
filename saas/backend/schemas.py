"""Schemas Pydantic."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class AccountCreate(BaseModel):
    num_conta: int
    corretora: str
    broker_server: str
    tipo_conta: str = Field(pattern="^(demo|real)$")
    metaapi_account_id: str | None = None
    metaapi_region: str = "new-york"
    symbol_map: dict[str, str] = Field(default_factory=dict)


class AccountUpdate(BaseModel):
    is_active: bool | None = None
    metaapi_account_id: str | None = None
    connection_status: str | None = None
    symbol_map: dict[str, str] | None = None


class AccountOut(BaseModel):
    id: UUID
    user_id: UUID
    num_conta: int
    corretora: str
    broker_server: str
    tipo_conta: str
    metaapi_account_id: str | None
    metaapi_region: str | None
    connection_status: str
    symbol_map: dict
    is_active: bool
    created_at: datetime


class PortfolioConfigOut(BaseModel):
    id: UUID
    conta_id: UUID
    bot_slug: str
    is_enabled: bool
    risco_custom_pct: float | None
    max_drawdown_trava: float
    updated_at: datetime


class PortfolioConfigPatch(BaseModel):
    is_enabled: bool | None = None
    risco_custom_pct: float | None = Field(default=None, ge=0.1, le=2.0)
    max_drawdown_trava: float | None = Field(default=None, ge=1.0, le=50.0)


class SubscriptionOut(BaseModel):
    status_assinatura: str
    plano_id: str | None
    plano: dict | None = None


class BotCatalogOut(BaseModel):
    slug: str
    kind: str
    profile_name: str
    symbol_default: str
    magic_base: int
    risk_default_pct: float
    tier_minimo: str


class TradeOut(BaseModel):
    id: UUID
    conta_id: UUID
    ticket_mt5: int
    bot_slug: str
    ativo: str
    direcao: str
    magic_number: int
    volume: float
    pnl_financeiro: float
    pnl_percentual: float
    exit_type: str
    tempo_fechamento: datetime


class BillingWebhookIn(BaseModel):
    provider: str = Field(pattern="^(stripe|asaas|manual)$")
    external_id: str
    event_type: str
    user_id: UUID | None = None
    payload: dict = Field(default_factory=dict)
