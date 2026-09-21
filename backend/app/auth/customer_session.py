from datetime import datetime, timezone

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.session import hash_session_token
from app.db.session import get_db
from app.models import Customer, CustomerSession


CUSTOMER_COOKIE_NAME = "viralinmas_customer_session"


def _is_expired(expires_at: datetime) -> bool:
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return expires_at <= datetime.now(timezone.utc)


def get_current_customer(
    session_token: str | None = Cookie(
        default=None,
        alias=CUSTOMER_COOKIE_NAME,
    ),
    db: Session = Depends(get_db),
) -> Customer:
    if not session_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Belum login sebagai customer.",
        )

    customer_session = db.scalar(
        select(CustomerSession).where(
            CustomerSession.token_hash == hash_session_token(session_token),
            CustomerSession.revoked_at.is_(None),
        )
    )
    if customer_session is None or _is_expired(customer_session.expires_at):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session customer tidak valid atau sudah kedaluwarsa.",
        )

    customer = db.get(Customer, customer_session.customer_id)
    if customer is None or not customer.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Akun customer tidak aktif.",
        )
    return customer
