import hashlib
from datetime import datetime, timezone

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import AdminSession, AdminUser


COOKIE_NAME = "viralinmas_session"


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def get_current_admin(
    session_token: str | None = Cookie(
        default=None,
        alias=COOKIE_NAME,
    ),
    db: Session = Depends(get_db),
) -> AdminUser:
    if not session_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Belum login.",
        )

    token_hash = hash_session_token(session_token)

    admin_session = db.scalar(
        select(AdminSession).where(
            AdminSession.token_hash == token_hash,
            AdminSession.revoked_at.is_(None),
        )
    )

    if admin_session is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session tidak valid.",
        )

    now = datetime.now(timezone.utc)

    if admin_session.expires_at <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session sudah kedaluwarsa.",
        )

    admin = db.get(AdminUser, admin_session.admin_user_id)

    if (
        admin is None
        or not admin.is_active
        or getattr(admin, "admin_status", "ACTIVE") != "ACTIVE"
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Akun tidak aktif.",
        )

    admin_session.last_seen_at = now
    db.commit()

    return admin