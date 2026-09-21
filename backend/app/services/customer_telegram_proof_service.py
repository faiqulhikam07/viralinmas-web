import hashlib
import hmac
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    CustomerTelegramLoginRequest,
    CustomerTelegramLoginRequestStatus,
    CustomerTelegramProofEvent,
)
from app.services.customer_telegram_login_service import (
    verify_customer_telegram_login_request,
)


class CustomerTelegramProofError(Exception):
    pass


def _secret() -> str:
    configured = settings.customer_telegram_proof_secret
    value = (
        configured.get_secret_value()
        if hasattr(configured, "get_secret_value")
        else (configured or "")
    )
    if not value or value.casefold() in {"change_me", "changeme", "secret"}:
        raise CustomerTelegramProofError("Proof credential is not configured.")
    return value


def canonical_proof_message(
    *,
    method: str,
    path: str,
    key_id: str,
    issued_at: str,
    event_id: str,
    raw_body: bytes,
) -> bytes:
    body_hash = hashlib.sha256(raw_body).hexdigest()
    return "\n".join(
        [method.upper(), path, key_id, issued_at, event_id, body_hash]
    ).encode("utf-8")


def expected_signature(
    *,
    method: str,
    path: str,
    key_id: str,
    issued_at: str,
    event_id: str,
    raw_body: bytes,
) -> str:
    return hmac.new(
        _secret().encode("utf-8"),
        canonical_proof_message(
            method=method,
            path=path,
            key_id=key_id,
            issued_at=issued_at,
            event_id=event_id,
            raw_body=raw_body,
        ),
        hashlib.sha256,
    ).hexdigest()


def validate_proof_headers(
    *,
    method: str,
    path: str,
    raw_body: bytes,
    key_id: str,
    issued_at: str,
    event_id: str,
    signature: str,
) -> None:
    if not settings.customer_telegram_proof_key_id or key_id != settings.customer_telegram_proof_key_id:
        raise CustomerTelegramProofError("Invalid proof key.")
    if not event_id or len(event_id) > 200:
        raise CustomerTelegramProofError("Invalid proof event.")
    try:
        issued = int(issued_at)
    except (TypeError, ValueError) as exc:
        raise CustomerTelegramProofError("Invalid proof timestamp.") from exc
    if abs(int(datetime.now(timezone.utc).timestamp()) - issued) > settings.customer_telegram_proof_max_skew_seconds:
        raise CustomerTelegramProofError("Proof timestamp outside allowed skew.")
    supplied = signature.removeprefix("sha256=").strip().lower()
    expected = expected_signature(
        method=method,
        path=path,
        key_id=key_id,
        issued_at=issued_at,
        event_id=event_id,
        raw_body=raw_body,
    )
    if not hmac.compare_digest(expected, supplied):
        raise CustomerTelegramProofError("Invalid proof signature.")


def accept_customer_telegram_proof(
    db: Session,
    *,
    challenge: str,
    telegram_user_id: int,
    telegram_username: str | None,
    bot_key: str,
    key_id: str,
    event_id: str,
    payload_hash: str,
) -> CustomerTelegramLoginRequest:
    if not settings.customer_telegram_auth_bot_key or bot_key != settings.customer_telegram_auth_bot_key:
        raise CustomerTelegramProofError("Invalid proof bot identity.")
    event_hash = hashlib.sha256(event_id.encode("utf-8")).hexdigest()
    existing = db.scalar(
        select(CustomerTelegramProofEvent)
        .where(CustomerTelegramProofEvent.event_id_hash == event_hash)
        .with_for_update()
    )
    if existing is not None:
        if (
            existing.payload_hash != payload_hash
            or existing.key_id != key_id
            or existing.bot_key != bot_key
        ):
            raise CustomerTelegramProofError("Proof event replay conflict.")
        return verify_customer_telegram_login_request(
            db, challenge, telegram_user_id, telegram_username, commit=False
        )
    db.add(
        CustomerTelegramProofEvent(
            event_id_hash=event_hash,
            payload_hash=payload_hash,
            key_id=key_id,
            bot_key=bot_key,
        )
    )
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise CustomerTelegramProofError("Proof event replay conflict.") from exc
    return verify_customer_telegram_login_request(
        db, challenge, telegram_user_id, telegram_username, commit=False
    )
