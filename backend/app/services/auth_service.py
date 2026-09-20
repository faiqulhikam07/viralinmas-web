import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from threading import RLock

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.password import verify_password
from app.models import AdminSession, AdminUser, AuditLog


SESSION_DURATION = timedelta(hours=12)

# Rate limiting settings: 5 failed attempts per 5 minutes per IP/username
LOGIN_MAX_FAILED_ATTEMPTS = 5
LOGIN_LOCKOUT_WINDOW = timedelta(minutes=5)
_failed_login_attempts: dict[str, list[datetime]] = {}
_rate_limit_lock = RLock()
_MAX_RATE_LIMIT_IDENTIFIERS = 10_000


def _normalize_identifier(identifier: str | None) -> str:
    return (identifier or "unknown").strip().casefold()


def _prune_expired(now: datetime) -> None:
    expired = [
        identifier
        for identifier, attempts in _failed_login_attempts.items()
        if not any(now - attempt < LOGIN_LOCKOUT_WINDOW for attempt in attempts)
    ]
    for identifier in expired:
        _failed_login_attempts.pop(identifier, None)


def is_login_rate_limited(identifier: str) -> bool:
    """Check if the given identifier (IP or username) is rate-limited."""
    now = datetime.now(timezone.utc)
    key = _normalize_identifier(identifier)
    with _rate_limit_lock:
        attempts = [t for t in _failed_login_attempts.get(key, []) if now - t < LOGIN_LOCKOUT_WINDOW]
        if attempts:
            _failed_login_attempts[key] = attempts
        else:
            _failed_login_attempts.pop(key, None)
        _prune_expired(now)
        return len(attempts) >= LOGIN_MAX_FAILED_ATTEMPTS


def record_failed_login(identifier: str) -> None:
    """Record a failed login attempt."""
    now = datetime.now(timezone.utc)
    key = _normalize_identifier(identifier)
    with _rate_limit_lock:
        _prune_expired(now)
        attempts = _failed_login_attempts.setdefault(key, [])
        attempts.append(now)
        if len(_failed_login_attempts) > _MAX_RATE_LIMIT_IDENTIFIERS:
            oldest = min(
                _failed_login_attempts,
                key=lambda item: _failed_login_attempts[item][-1],
            )
            if oldest != key:
                _failed_login_attempts.pop(oldest, None)


def clear_failed_logins(identifier: str) -> None:
    """Clear failed login attempts upon successful login."""
    with _rate_limit_lock:
        _failed_login_attempts.pop(_normalize_identifier(identifier), None)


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
    username_key = _normalize_identifier(username)
    ip_key = _normalize_identifier(ip_address)

    if is_login_rate_limited(ip_key) or is_login_rate_limited(username_key):
        return None

    admin = db.scalar(
        select(AdminUser).where(AdminUser.username == username)
    )

    if admin is None:
        record_failed_login(ip_key)
        record_failed_login(username_key)
        return None

    if not admin.is_active:
        record_failed_login(ip_key)
        record_failed_login(username_key)
        return None

    if not verify_password(password, admin.password_hash):
        record_failed_login(ip_key)
        record_failed_login(username_key)
        return None

    clear_failed_logins(ip_key)
    clear_failed_logins(username_key)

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