import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.password import verify_password
from app.models import AdminSession, AdminUser, AuditLog


SESSION_DURATION = timedelta(hours=12)


def _hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def login_admin(
    db: Session,
    username: str,
    password: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> tuple[AdminUser, str, datetime] | None:
    username = username.strip()

    admin = db.scalar(
        select(AdminUser).where(AdminUser.username == username)
    )

    if admin is None:
        return None

    if not admin.is_active:
        return None

    if not verify_password(password, admin.password_hash):
        return None

    session_token = secrets.token_urlsafe(48)
    token_hash = _hash_session_token(session_token)

    now = datetime.now(timezone.utc)
    expires_at = now + SESSION_DURATION

    admin_session = AdminSession(
        admin_user_id=admin.id,
        token_hash=token_hash,
        ip_address=ip_address,
        user_agent=user_agent,
        expires_at=expires_at,
        last_seen_at=now,
    )

    audit_log = AuditLog(
        admin_user_id=admin.id,
        action="auth.login",
        resource_type="admin_user",
        resource_id=str(admin.id),
        description="Admin login berhasil",
        ip_address=ip_address,
        user_agent=user_agent,
    )

    db.add(admin_session)
    db.add(audit_log)
    db.commit()

    return admin, session_token, expires_at

def logout_admin(
    db: Session,
    admin: AdminUser,
    session_token: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> bool:
    token_hash = _hash_session_token(session_token)

    admin_session = db.scalar(
        select(AdminSession).where(
            AdminSession.token_hash == token_hash,
            AdminSession.admin_user_id == admin.id,
            AdminSession.revoked_at.is_(None),
        )
    )

    if admin_session is None:
        return False

    now = datetime.now(timezone.utc)
    admin_session.revoked_at = now

    audit_log = AuditLog(
        admin_user_id=admin.id,
        action="auth.logout",
        resource_type="admin_user",
        resource_id=str(admin.id),
        description="Admin logout berhasil",
        ip_address=ip_address,
        user_agent=user_agent,
    )

    db.add(audit_log)
    db.commit()

    return True