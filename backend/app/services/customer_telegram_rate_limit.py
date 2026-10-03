"""DB-backed budgets for the customer Telegram passwordless login surfaces.

The browser request/status/exchange endpoints and the trusted bot proof
endpoint are the only unauthenticated entry points of the customer identity
contract, and every one of them is reachable by anyone on the public
internet. The adapter contract in
``docs/architecture/CUSTOMER_TELEGRAM_LOGIN_ADAPTER.md`` therefore requires
rate limiting by source identity, per-challenge budget, bot credential, and a
bounded global budget.

This module reuses the existing ``admin_login_attempts`` table and its
PostgreSQL advisory-lock serialization through
:mod:`app.services.auth_service`, using a dedicated ``ctlg:`` identifier
namespace so customer Telegram traffic never consumes or resets ADMIN login
throttle counters (the same namespacing precedent as ``reauth:*``).

Every identifier component is hashed before it is stored. A raw challenge,
raw IP, or raw credential key id is never written to the throttle table, and
nothing here returns, logs, or audits those raw values.

The limiter fails closed: when a budget is exhausted the caller is refused
with ``429`` before any challenge row, proof event, customer row, or customer
session is touched.
"""

import hashlib
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.config import settings
from app.services.auth_service import (
    acquire_login_rate_limit_locks,
    is_login_rate_limited,
    record_failed_login,
)


NAMESPACE = "ctlg"

ACTION_REQUEST = "request"
ACTION_STATUS = "status"
ACTION_EXCHANGE = "exchange"
ACTION_PROOF = "proof"

# Per-challenge budgets are derived from the protocol shape rather than being
# operator-tunable: the browser UX polls at most ``maxPollAttempts`` times for a
# single challenge and exchanges it exactly once on success.
STATUS_CHALLENGE_MAX_ATTEMPTS = 240
EXCHANGE_CHALLENGE_MAX_ATTEMPTS = 5
GLOBAL_REQUEST_MAX_ATTEMPTS = 600


class CustomerTelegramRateLimitedError(Exception):
    """A customer Telegram login budget is exhausted for this caller."""


# One generic message for every exhausted budget. It never reveals whether a
# challenge, proof, credential, or identity exists.
RATE_LIMITED_DETAIL = "Terlalu banyak percobaan login. Silakan coba lagi nanti."


def _window() -> timedelta:
    return timedelta(minutes=settings.customer_telegram_rate_limit_window_minutes)


def _hashed(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:32]


def _identifier(action: str, dimension: str, value: str | None) -> str | None:
    if not value:
        return None
    return f"{NAMESPACE}:{action}:{dimension}:{_hashed(value)}"


def _budgets(
    *,
    action: str,
    ip_address: str | None,
    client_max_attempts: int,
    scope: str | None,
    scope_max_attempts: int | None,
    credential: str | None,
    credential_max_attempts: int | None,
    global_max_attempts: int | None,
) -> list[tuple[str, int]]:
    budgets = [
        (
            identifier,
            max_attempts,
        )
        for identifier, max_attempts in (
            (_identifier(action, "ip", ip_address), client_max_attempts),
            (_identifier(action, "scope", scope), scope_max_attempts),
            (_identifier(action, "cred", credential), credential_max_attempts),
            (_identifier(action, "global", "all"), global_max_attempts),
        )
        if identifier is not None and max_attempts is not None
    ]
    return budgets


def enforce_customer_telegram_budget(
    db: Session,
    *,
    action: str,
    ip_address: str | None = None,
    client_max_attempts: int,
    scope: str | None = None,
    scope_max_attempts: int | None = None,
    credential: str | None = None,
    credential_max_attempts: int | None = None,
    global_max_attempts: int | None = None,
) -> None:
    """Charge one unit against every configured budget, or fail closed.

    Raises :class:`CustomerTelegramRateLimitedError` when any budget is already
    exhausted. The check and the charge run inside one transaction guarded by
    the shared advisory locks, so concurrent workers cannot both slip past the
    last remaining unit of a budget.
    """
    budgets = _budgets(
        action=action,
        ip_address=ip_address,
        client_max_attempts=client_max_attempts,
        scope=scope,
        scope_max_attempts=scope_max_attempts,
        credential=credential,
        credential_max_attempts=credential_max_attempts,
        global_max_attempts=global_max_attempts,
    )
    if not budgets:
        return

    identifiers = [identifier for identifier, _ in budgets]
    acquire_login_rate_limit_locks(db, *identifiers)

    window = _window()
    if any(
        is_login_rate_limited(db, identifier, max_attempts=max_attempts, window=window)
        for identifier, max_attempts in budgets
    ):
        db.rollback()
        raise CustomerTelegramRateLimitedError(action)

    for identifier in identifiers:
        record_failed_login(db, identifier)
    db.commit()


def charge_login_request_budget(db: Session, *, ip_address: str | None) -> None:
    enforce_customer_telegram_budget(
        db,
        action=ACTION_REQUEST,
        ip_address=ip_address,
        client_max_attempts=settings.customer_telegram_request_rate_limit,
        global_max_attempts=GLOBAL_REQUEST_MAX_ATTEMPTS,
    )


def charge_login_status_budget(
    db: Session,
    *,
    ip_address: str | None,
    challenge_hash: str,
) -> None:
    enforce_customer_telegram_budget(
        db,
        action=ACTION_STATUS,
        ip_address=ip_address,
        client_max_attempts=settings.customer_telegram_status_rate_limit,
        scope=challenge_hash,
        scope_max_attempts=STATUS_CHALLENGE_MAX_ATTEMPTS,
    )


def charge_login_exchange_budget(
    db: Session,
    *,
    ip_address: str | None,
    challenge_hash: str,
) -> None:
    enforce_customer_telegram_budget(
        db,
        action=ACTION_EXCHANGE,
        ip_address=ip_address,
        client_max_attempts=settings.customer_telegram_exchange_rate_limit,
        scope=challenge_hash,
        scope_max_attempts=EXCHANGE_CHALLENGE_MAX_ATTEMPTS,
    )


def charge_login_proof_budget(
    db: Session,
    *,
    ip_address: str | None,
    key_id: str,
) -> None:
    enforce_customer_telegram_budget(
        db,
        action=ACTION_PROOF,
        ip_address=ip_address,
        client_max_attempts=settings.customer_telegram_proof_rate_limit,
        credential=key_id,
        credential_max_attempts=settings.customer_telegram_proof_credential_rate_limit,
    )