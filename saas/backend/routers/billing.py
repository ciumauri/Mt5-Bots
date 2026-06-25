"""Webhooks de billing — Fase 4."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Request

from backend.schemas import BillingWebhookIn
from backend.services.billing_processor import process_billing_event

router = APIRouter(prefix="/billing", tags=["billing"])


@router.post("/webhook")
async def billing_webhook(body: BillingWebhookIn):
    return process_billing_event(
        provider=body.provider,
        external_id=body.external_id,
        event_type=body.event_type,
        user_id=str(body.user_id) if body.user_id else None,
        payload=body.payload,
    )


@router.post("/webhook/stripe")
async def stripe_webhook(request: Request):
    payload = await request.json()
    event_type = payload.get("type", "")
    data = payload.get("data", {}).get("object", {})
    user_id = data.get("metadata", {}).get("user_id")
    return process_billing_event(
        provider="stripe",
        external_id=payload.get("id", ""),
        event_type=event_type,
        user_id=user_id,
        payload=payload,
    )


@router.post("/webhook/asaas")
async def asaas_webhook(request: Request):
    payload = await request.json()
    event_type = payload.get("event", "")
    user_id = payload.get("payment", {}).get("externalReference")
    return process_billing_event(
        provider="asaas",
        external_id=str(payload.get("id", "")),
        event_type=event_type,
        user_id=user_id,
        payload=payload,
    )

