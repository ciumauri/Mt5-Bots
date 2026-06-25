"""Gate de assinatura."""

from __future__ import annotations

from fastapi import HTTPException, status

from backend.services.catalog import subscription_is_active


def require_active_subscription(profile: dict) -> None:
    if not subscription_is_active(profile):
        raise HTTPException(
            status.HTTP_402_PAYMENT_REQUIRED,
            f"Assinatura '{profile.get('status_assinatura')}' — ative o plano para operar",
        )
