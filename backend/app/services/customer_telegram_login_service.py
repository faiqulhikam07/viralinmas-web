import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    Customer,
    CustomerSession,
    CustomerTelegramLoginRequest,
    CustomerTelegramLoginRequestStatus,
)
from app.services.customer_session_service import create_customer_session


class CustomerTelegramLoginRequestError(Exception):
    pass


class CustomerTelegramLoginRequestNotFoundError(CustomerTelegramLoginRequestError):
    pass


class CustomerTelegramLoginRequestExpiredError(CustomerTelegramLoginRequestError):
    pass


class CustomerTelegramLoginRequestNotReadyError(CustomerTelegramLoginRequestError):
    pass


class CustomerTelegramLoginRequestConflictError(CustomerTelegramLoginRequestError):
    pass


class CustomerTelegramLoginInactiveCustomerError(CustomerTelegramLoginRequestError):
    pass


def hash_customer_telegram_challenge(challenge: str) -> str:
    return hashlib.sha256(challenge.encode("utf-8")).hexdigest()


def _normalize_username(username: str | None) -> str | None:
    if username is None:
        return None
    normalized = username.strip().lstrip("@")
    return normalized or None


def _load_request_for_update(
    db: Session,
    challenge: str,
) -> CustomerTelegramLoginRequest:
    challenge_hash = hash_customer_telegram_challenge(challenge)
    request = db.scalar(
        select(CustomerTelegramLoginRequest)
        .where(CustomerTelegramLoginRequest.challenge_hash == challenge_hash)
        .with_for_update()
    )
    if request is None:
        raise CustomerTelegramLoginRequestNotFoundError("Login request tidak ditemukan.")
    return request


def _database_clock(db: Session):
    """Use wall-clock time on PostgreSQL, not transaction-start ``now()``."""
    if db.get_bind().dialect.name == "postgresql":
        return func.clock_timestamp()
    return func.now()


def _assert_unexpired(
    db: Session,
    request: CustomerTelegramLoginRequest,
) -> None:
    expired_request_id = db.scalar(
        select(CustomerTelegramLoginRequest.id).where(
            CustomerTelegramLoginRequest.id == request.id,
            CustomerTelegramLoginRequest.expires_at <= _database_clock(db),
        )
    )
    if expired_request_id is not None:
        raise CustomerTelegramLoginRequestExpiredError(
            "Login request sudah kedaluwarsa."
        )


def _consume_request_before_expiry(
    db: Session,
    request: CustomerTelegramLoginRequest,
) -> None:
    result = db.execute(
        update(CustomerTelegramLoginRequest)
        .where(
            CustomerTelegramLoginRequest.id == request.id,
            CustomerTelegramLoginRequest.status == CustomerTelegramLoginRequestStatus.VERIFIED,
            CustomerTelegramLoginRequest.expires_at > _database_clock(db),
        )
        .values(
            status=CustomerTelegramLoginRequestStatus.CONSUMED,
            consumed_at=_database_clock(db),
        )
    )
    if result.rowcount != 1:
        db.rollback()
        raise CustomerTelegramLoginRequestExpiredError(
            "Login request sudah kedaluwarsa."
        )


def create_customer_telegram_login_request(
    db: Session,
) -> tuple[CustomerTelegramLoginRequest, str, datetime]:
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(
        minutes=settings.customer_telegram_login_request_ttl_minutes
    )

    for _ in range(5):
        challenge = secrets.token_urlsafe(48)
        request = CustomerTelegramLoginRequest(
            challenge_hash=hash_customer_telegram_challenge(challenge),
            status=CustomerTelegramLoginRequestStatus.PENDING,
            expires_at=expires_at,
        )
        db.add(request)
        try:
            db.commit()
            db.refresh(request)
            return request, challenge, expires_at
        except IntegrityError:
            db.rollback()

    raise CustomerTelegramLoginRequestConflictError(
        "Tidak dapat membuat login request karena challenge bentrok."
    )


def verify_customer_telegram_login_request(
    db: Session,
    challenge: str,
    telegram_user_id: int,
    telegram_username: str | None = None,
    *,
    commit: bool = True,
) -> CustomerTelegramLoginRequest:
    if telegram_user_id <= 0:
        raise ValueError("telegram_user_id harus bernilai positif.")

    request = _load_request_for_update(db, challenge)
    _assert_unexpired(db, request)

    if request.status == CustomerTelegramLoginRequestStatus.CONSUMED:
        raise CustomerTelegramLoginRequestConflictError(
            "Login request sudah digunakan."
        )

    if request.status == CustomerTelegramLoginRequestStatus.VERIFIED:
        if request.verified_telegram_user_id != telegram_user_id:
            raise CustomerTelegramLoginRequestConflictError(
                "Login request sudah diikat ke Telegram user lain."
            )
        username = _normalize_username(telegram_username)
        if request.verified_telegram_username != username:
            result = db.execute(
                update(CustomerTelegramLoginRequest)
                .where(
                    CustomerTelegramLoginRequest.id == request.id,
                    CustomerTelegramLoginRequest.status
                    == CustomerTelegramLoginRequestStatus.VERIFIED,
                    CustomerTelegramLoginRequest.verified_telegram_user_id
                    == telegram_user_id,
                    CustomerTelegramLoginRequest.expires_at > _database_clock(db),
                )
                .values(verified_telegram_username=username)
            )
            if result.rowcount != 1:
                db.rollback()
                raise CustomerTelegramLoginRequestExpiredError(
                    "Login request sudah kedaluwarsa."
                )
            if commit:
                db.commit()
                db.refresh(request)
        return request

    if request.status != CustomerTelegramLoginRequestStatus.PENDING:
        raise CustomerTelegramLoginRequestConflictError(
            "Login request tidak dapat diverifikasi pada status ini."
        )

    result = db.execute(
        update(CustomerTelegramLoginRequest)
        .where(
            CustomerTelegramLoginRequest.id == request.id,
            CustomerTelegramLoginRequest.status
            == CustomerTelegramLoginRequestStatus.PENDING,
            CustomerTelegramLoginRequest.expires_at > _database_clock(db),
        )
        .values(
            status=CustomerTelegramLoginRequestStatus.VERIFIED,
            verified_at=_database_clock(db),
            verified_telegram_user_id=telegram_user_id,
            verified_telegram_username=_normalize_username(telegram_username),
        )
    )
    if result.rowcount != 1:
        db.rollback()
        raise CustomerTelegramLoginRequestExpiredError(
            "Login request sudah kedaluwarsa."
        )
    if commit:
        db.commit()
        db.refresh(request)
    return request


def _resolve_customer(
    db: Session,
    request: CustomerTelegramLoginRequest,
) -> Customer:
    telegram_user_id = request.verified_telegram_user_id
    if telegram_user_id is None:
        raise CustomerTelegramLoginRequestConflictError(
            "Login request belum memiliki Telegram user ID."
        )

    customer = db.scalar(
        select(Customer)
        .where(Customer.telegram_user_id == telegram_user_id)
        .with_for_update()
    )
    if customer is None:
        customer = Customer(
            telegram_user_id=telegram_user_id,
            telegram_username=request.verified_telegram_username,
        )
        db.add(customer)
        db.flush()
        return customer

    if not customer.is_active:
        raise CustomerTelegramLoginInactiveCustomerError(
            "Akun customer tidak aktif."
        )

    username = _normalize_username(request.verified_telegram_username)
    if customer.telegram_username != username:
        customer.telegram_username = username
    return customer


def exchange_customer_telegram_login_request(
    db: Session,
    challenge: str,
) -> tuple[Customer, CustomerSession, str, datetime]:
    for attempt in range(2):
        try:
            request = _load_request_for_update(db, challenge)
            if request.status == CustomerTelegramLoginRequestStatus.CONSUMED:
                raise CustomerTelegramLoginRequestConflictError(
                    "Login request sudah digunakan."
                )
            if request.status != CustomerTelegramLoginRequestStatus.VERIFIED:
                raise CustomerTelegramLoginRequestNotReadyError(
                    "Login request belum siap ditukar."
                )
            _assert_unexpired(db, request)

            customer = _resolve_customer(db, request)
            customer_session, session_token, expires_at = (
                create_customer_session(db, customer, commit=False)
            )
            _consume_request_before_expiry(db, request)
            db.commit()
            db.refresh(customer_session)
            return customer, customer_session, session_token, expires_at
        except IntegrityError:
            db.rollback()
            if attempt == 0:
                continue
            raise

    raise CustomerTelegramLoginRequestConflictError(
        "Login request tidak dapat ditukar karena bentrok."
    )
