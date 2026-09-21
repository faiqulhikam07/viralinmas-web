import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.session import hash_session_token
from app.core.config import settings
from app.models import Customer, CustomerSession


def create_customer_session(
    db: Session,
    customer: Customer,
    *,
    commit: bool = True,
) -> tuple[CustomerSession, str, datetime]:
    session_token = secrets.token_urlsafe(48)
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(hours=settings.customer_session_ttl_hours)
    customer_session = CustomerSession(
        customer_id=customer.id,
        token_hash=hash_session_token(session_token),
        expires_at=expires_at,
    )
    db.add(customer_session)
    if commit:
        db.commit()
        db.refresh(customer_session)
    else:
        db.flush()
    return customer_session, session_token, expires_at


def get_customer_session(
    db: Session,
    session_token: str,
) -> CustomerSession | None:
    customer_session = db.scalar(
        select(CustomerSession).where(
            CustomerSession.token_hash == hash_session_token(session_token),
            CustomerSession.revoked_at.is_(None),
        )
    )
    if customer_session is None:
        return None
    expires_at = customer_session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= datetime.now(timezone.utc):
        return None
    return customer_session


def revoke_customer_session(
    db: Session,
    *,
    customer_id: int,
    session_token: str,
) -> bool:
    customer_session = db.scalar(
        select(CustomerSession).where(
            CustomerSession.token_hash == hash_session_token(session_token),
            CustomerSession.customer_id == customer_id,
            CustomerSession.revoked_at.is_(None),
        )
    )
    if customer_session is None:
        return False

    customer_session.revoked_at = datetime.now(timezone.utc)
    db.commit()
    return True
