"""COM-009 public provider webhook routes.

Deliberately separate from the admin-only commerce APIs:

- **No customer/admin session.** Authenticity comes exclusively from the
  provider signature; there is no RBAC dependency on this router and no way
  for frontend/admin input to reach a payment transition.
- **No generic "mark paid" surface.** The only accepted input is a signed
  provider notification, parsed by the provider module and decided by the
  provider-neutral webhook service.
- **Fail closed by default.** The endpoint rejects everything until an owner
  enables it *and* provisions the same Secret Key the provider
  uses to sign notifications. A missing secret answers
  ``503`` and never processes anything.
- **Bounded, non-leaking responses.** The raw body is size-limited, error
  responses carry a fixed reason token only (never a secret, signature, or
  provider payload), and a non-2xx reply is reserved for notifications that
  must not take effect.

Acknowledgement semantics follow the official provider contract: HTTP ``2xx``
confirms receipt and stops provider retries.
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models import CommercePayment
from app.services import commerce_payment_webhook_service as webhook_service
from app.services.commerce_payment_webhook_service import ProviderWebhookReason
from app.services.doku_checkout_notification import (
    DOKUNotificationConfig,
    DOKUNotificationConfigError,
    DOKUNotificationError,
    build_notification_event,
)
from app.services.klikqris_mypg_notification import (
    KlikQRISMyPGNotificationConfig,
    KlikQRISMyPGNotificationConfigError,
    KlikQRISMyPGNotificationError,
    build_notification_event as build_mypg_notification_event,
)


WEBHOOK_ROUTE_PREFIX = "/commerce/webhooks"
DOKU_NOTIFICATION_ROUTE_PATH = f"{WEBHOOK_ROUTE_PREFIX}/doku"
KLIKQRIS_MYPG_NOTIFICATION_ROUTE_PATH = f"{WEBHOOK_ROUTE_PREFIX}/klikqris-mypg"

router = APIRouter(
    prefix=WEBHOOK_ROUTE_PREFIX,
    tags=["commerce-webhooks"],
)


def _accepted(reason: ProviderWebhookReason) -> JSONResponse:
    return JSONResponse(
        status_code=200,
        content={"status": "accepted", "outcome": reason.value},
    )


def _rejected(reason: ProviderWebhookReason) -> JSONResponse:
    return JSONResponse(
        status_code=webhook_service.REASON_HTTP_STATUS[reason],
        content={"status": "rejected", "reason": reason.value},
    )


@router.post(
    "/doku",
    name="doku-payment-notification",
    status_code=200,
    include_in_schema=False,
)
async def doku_payment_notification(
    request: Request,
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Receive one DOKU Checkout payment notification."""
    if not settings.doku_webhook_enabled:
        return JSONResponse(status_code=404, content={"detail": "Not Found."})

    try:
        config = DOKUNotificationConfig.from_settings(settings)
    except DOKUNotificationConfigError:
        return JSONResponse(
            status_code=503,
            content={"status": "rejected", "reason": "not-configured"},
        )

    raw_body = await request.body()
    if len(raw_body) > config.max_body_bytes:
        return _rejected(ProviderWebhookReason.BODY_TOO_LARGE)

    try:
        event = build_notification_event(
            config=config,
            headers=request.headers,
            raw_body=raw_body,
            request_path=request.url.path,
        )
    except DOKUNotificationError as error:
        return _rejected(error.reason)

    result = webhook_service.process_provider_webhook(db, event=event)
    if not result.accepted:
        return _rejected(result.reason)
    return _accepted(result.reason)


def _parse_mypg_reference(raw_body: bytes) -> str | None:
    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    data = payload.get("data")
    if not isinstance(data, dict):
        return None
    return data.get("order_id")


def _resolve_mypg_payment_context(
    db: Session, order_id: str
) -> tuple[CommercePayment, str] | None:
    """Return (payment, expected_signature) for a KlikQRIS MY PG callback.

    Fails closed when:
    - payment not found
    - provider_code mismatch
    - no stored signature
    - payable_amount missing for MY PG transaction
    """
    payment = db.scalar(
        select(CommercePayment).where(
            CommercePayment.provider_code == "KLIKQRIS_MYPG_SANDBOX",
            CommercePayment.payment_reference == order_id,
            CommercePayment.provider_payment_id == order_id,
        )
    )
    if payment is None:
        return None
    provider_payload = payment.provider_payload or {}
    signature = str(provider_payload.get("signature", "")).strip()
    if not signature:
        return None
    if payment.payable_amount is None:
        return None
    return payment, signature


@router.post(
    "/klikqris-mypg",
    name="klikqris-mypg-payment-notification",
    status_code=200,
    include_in_schema=False,
)
async def klikqris_mypg_payment_notification(
    request: Request,
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Receive one KlikQRIS MY PG payment notification."""
    if not settings.klikqris_mypg_sandbox_enabled:
        return JSONResponse(status_code=404, content={"detail": "Not Found."})

    try:
        config = KlikQRISMyPGNotificationConfig.from_settings(settings)
    except KlikQRISMyPGNotificationConfigError:
        return JSONResponse(
            status_code=503,
            content={"status": "rejected", "reason": "not-configured"},
        )

    raw_body = await request.body()
    if len(raw_body) > config.max_body_bytes:
        return _rejected(ProviderWebhookReason.BODY_TOO_LARGE)

    order_id = _parse_mypg_reference(raw_body)
    if not order_id:
        return _rejected(ProviderWebhookReason.MALFORMED)

    context = _resolve_mypg_payment_context(db, order_id)
    if context is None:
        return _rejected(ProviderWebhookReason.UNKNOWN_REFERENCE)
    payment, expected_signature = context

    try:
        event = build_mypg_notification_event(
            config=config,
            headers=request.headers,
            raw_body=raw_body,
            request_path=request.url.path,
            expected_signature=expected_signature,
            server_amount=payment.amount,
            provider_payable_amount=payment.payable_amount,
        )
    except KlikQRISMyPGNotificationError as error:
        return _rejected(error.reason)

    result = webhook_service.process_provider_webhook(db, event=event)
    if not result.accepted:
        return _rejected(result.reason)
    return _accepted(result.reason)