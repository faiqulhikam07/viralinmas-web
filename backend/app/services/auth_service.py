import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, or_, select, text
from sqlalchemy.orm import Session

from app.auth.password import verify_password
from app.models import (
    AdminLoginAttempt,
    AdminRole,
    AdminSession,
    AdminUser,
    AuditLog,
)


SESSION_DURATION = timedelta(hours=12)

# Rate limiting settings: 5 failed attempts per 5 minutes per IP/username/email.
LOGIN_MAX_FAILED_ATTEMPTS = 5
LOGIN_LOCKOUT_WINDOW = timedelta(minutes=5)


def _normalize_identifier(identifier: str | None) -> str:
    return (identifier or "unknown").strip().casefold()


def _rate_limit_identifiers(*identifiers: str | None) -> tuple[str, ...]:
    """Return stable unique throttle keys so equal IP/identity values count once."""
    return tuple(sorted({_normalize_identifier(identifier) for identifier in identifiers}))


def _get_window_start() -> datetime:
    return datetime.now(timezone.utc) - LOGIN_LOCKOUT_WINDOW


def _advisory_lock_key(identifier: str) -> int:
    """Stable signed 64-bit key for PostgreSQL transaction advisory locks."""
    digest = hashlib.sha256(
        f"viralinmas-admin-login-rate-limit:{identifier}".encode("utf-8")
    ).digest()
    return int.from_bytes(digest[:8], byteorder="big", signed=True)


def acquire_login_rate_limit_locks(db: Session, *identifiers: str) -> None:
    """Serialize check+record for each login throttle key on PostgreSQL."""
    bind = db.get_bind()
    if bind.dialect.name != "postgresql":
        return

    for key in _rate_limit_identifiers(*identifiers):
        db.execute(
            text("SELECT pg_advisory_xact_lock(:lock_key)"),
            {"lock_key": _advisory_lock_key(key)},
        )


def is_login_rate_limited(
    db: Session,
    identifier: str,
    *,
    max_attempts: int = LOGIN_MAX_FAILED_ATTEMPTS,
    window: timedelta = LOGIN_LOCKOUT_WINDOW,
) -> bool:
    """Check if the given identifier (IP, username, or email) is rate-limited.

    ``max_attempts``/``window`` default to the ADMIN login policy. Other
    namespaces (for example ``ctlg:*`` customer Telegram budgets) pass their own
    budget so they reuse this single DB-backed counter without changing the
    ADMIN login policy.
    """
    key = _normalize_identifier(identifier)
    window_start = datetime.now(timezone.utc) - window

    count = db.scalar(
        select(func.count(AdminLoginAttempt.id)).where(
            AdminLoginAttempt.identifier == key,
            AdminLoginAttempt.attempt_at >= window_start,
            AdminLoginAttempt.success.is_(False),
        )
    )
    return (count or 0) >= max_attempts


def record_failed_login(db: Session, identifier: str) -> None:
    """Record a failed login attempt."""
    key = _normalize_identifier(identifier)
    attempt = AdminLoginAttempt(
        identifier=key,
        attempt_at=datetime.now(timezone.utc),
        success=False,
    )
    db.add(attempt)
    db.flush()


def record_successful_login(db: Session, identifier: str) -> None:
    """Record a successful login attempt (for audit/analytics)."""
    key = _normalize_identifier(identifier)
    attempt = AdminLoginAttempt(
        identifier=key,
        attempt_at=datetime.now(timezone.utc),
        success=True,
    )
    db.add(attempt)
    db.flush()


def clear_failed_logins(db: Session, identifier: str) -> None:
    """Clear failed login attempts upon successful login."""
    key = _normalize_identifier(identifier)
    window_start = _get_window_start()
    db.execute(
        delete(AdminLoginAttempt).where(
            AdminLoginAttempt.identifier == key,
            AdminLoginAttempt.attempt_at >= window_start,
            AdminLoginAttempt.success.is_(False),
        )
    )


def verify_sensitive_action_password(
    db: Session,
    admin: AdminUser,
    password: str,
    ip_address: str | None = None,
) -> bool:
    """Fail-closed current-password proof for sensitive authenticated actions.

    The proof is scoped to the current mutation: no reusable re-auth token is
    issued. Failed proofs are throttled in the existing DB-backed limiter under
    namespaced identifiers so they never collide with normal login counters.
    PostgreSQL advisory transaction locks keep check->record/reset atomic
    across workers.
    """
    raw_identifiers: list[str] = [f"reauth:user:{admin.id}"]
    if ip_address:
        raw_identifiers.append(f"reauth:ip:{_normalize_identifier(ip_address)}")
    identifiers = _rate_limit_identifiers(*raw_identifiers)

    acquire_login_rate_limit_locks(db, *identifiers)

    if any(is_login_rate_limited(db, key) for key in identifiers):
        db.rollback()
        return False

    if not verify_password(password, admin.password_hash):
        for key in identifiers:
            record_failed_login(db, key)
        db.commit()
        return False

    for key in identifiers:
        clear_failed_logins(db, key)
    db.commit()
    return True


def _hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _owner_verified_email_login_enforced() -> bool:
    """Production rollout gate for OWNER verified-email login.

    The code path is complete but disabled by default so an existing production
    OWNER can attach and verify an email before operators flip the deployment
    flag. Tests enable it explicitly. No provider/production mutation is
    required to exercise the contract.
    """
    value = os.getenv("AUTH_OWNER_EMAIL_LOGIN_ENFORCED", "false")
    return value.strip().casefold() in {"1", "true", "yes", "on"}


def login_admin(
    db: Session,
    username: str,
    password: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> tuple[AdminUser, str, datetime] | None:
    identifier = username.strip()
    normalized_identifier = _normalize_identifier(identifier)
    identifiers = _rate_limit_identifiers(ip_address, normalized_identifier)

    acquire_login_rate_limit_locks(db, *identifiers)

    if any(is_login_rate_limited(db, key) for key in identifiers):
        db.rollback()
        return None

    # Preserve username login for DEV/current ADMIN compatibility while also
    # allowing verified-email login. Production OWNER enforcement below can
    # require the email path after rollout configuration is enabled.
    admin = db.scalar(
        select(AdminUser).where(
            or_(
                AdminUser.username == identifier,
                func.lower(AdminUser.email) == normalized_identifier,
            )
        )
    )

    credentials_valid = (
        admin is not None
        and admin.is_active
        and getattr(admin, "admin_status", "ACTIVE") == "ACTIVE"
        and verify_password(password, admin.password_hash)
    )

    if credentials_valid and admin is not None:
        if admin.role == AdminRole.OWNER and _owner_verified_email_login_enforced():
            credentials_valid = (
                admin.email is not None
                and admin.email_verified_at is not None
                and normalized_identifier == admin.email.casefold()
            )

    if not credentials_valid or admin is None:
        for key in identifiers:
            record_failed_login(db, key)
        db.commit()
        return None

    for key in identifiers:
        clear_failed_logins(db, key)
        record_successful_login(db, key)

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


def revoke_admin_session(
    db: Session,
    admin: AdminUser,
    session_id: int,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> bool:
    """Revoke a specific session by ID (owned by the admin)."""
    admin_session = db.scalar(
        select(AdminSession).where(
            AdminSession.id == session_id,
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
        action="auth.session_revoke",
        resource_type="admin_session",
        resource_id=str(session_id),
        description="Admin session revoked by owner",
        ip_address=ip_address,
        user_agent=user_agent,
    )

    db.add(audit_log)
    db.commit()

    return True


def revoke_all_other_sessions(
    db: Session,
    admin: AdminUser,
    current_session_token: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> int:
    """Revoke all other active sessions for the admin, keeping the current one."""
    current_token_hash = _hash_session_token(current_session_token)
    now = datetime.now(timezone.utc)

    current_session = db.scalar(
        select(AdminSession).where(
            AdminSession.token_hash == current_token_hash,
            AdminSession.admin_user_id == admin.id,
            AdminSession.revoked_at.is_(None),
            AdminSession.expires_at > now,
        )
    )

    if current_session is None:
        db.rollback()
        return 0

    other_sessions = db.scalars(
        select(AdminSession).where(
            AdminSession.admin_user_id == admin.id,
            AdminSession.revoked_at.is_(None),
            AdminSession.expires_at > now,
            AdminSession.id != current_session.id,
        )
    ).all()

    for session in other_sessions:
        session.revoked_at = now

    revoked_count = len(other_sessions)

    if revoked_count > 0:
        audit_log = AuditLog(
            admin_user_id=admin.id,
            action="auth.logout_all_others",
            resource_type="admin_user",
            resource_id=str(admin.id),
            description=f"Revoked {revoked_count} other session(s)",
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.add(audit_log)

    db.commit()

    return revoked_count


def get_admin_sessions(
    db: Session,
    admin: AdminUser,
) -> list[AdminSession]:
    """Get active, non-revoked sessions owned by one admin."""
    now = datetime.now(timezone.utc)
    return db.scalars(
        select(AdminSession)
        .where(
            AdminSession.admin_user_id == admin.id,
            AdminSession.revoked_at.is_(None),
            AdminSession.expires_at > now,
        )
        .order_by(AdminSession.created_at.desc())
    ).all()
