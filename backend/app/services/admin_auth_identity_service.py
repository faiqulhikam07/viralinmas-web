import hashlib
import os
import secrets
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.password import hash_password
from app.core.config import settings
from app.models import (
    AdminAuthChallenge,
    AdminAuthChallengePurpose,
    AdminAuthIdentity,
    AdminAuthState,
    AdminRole,
    AdminSession,
    AdminUser,
    AuditLog,
)


CHALLENGE_TTL = timedelta(minutes=30)
RESET_TTL = timedelta(minutes=20)


class AdminAuthDeliveryError(RuntimeError):
    pass


class AdminAuthTokenError(ValueError):
    pass


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def normalize_email(value: str) -> str:
    email = value.strip().casefold()
    if (
        not email
        or len(email) > 320
        or any(ch.isspace() for ch in email)
        or email.count("@") != 1
    ):
        raise ValueError("Format email tidak valid.")
    local, domain = email.split("@", 1)
    if not local or not domain or domain.startswith(".") or domain.endswith("."):
        raise ValueError("Format email tidak valid.")
    return email


def hash_challenge_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _public_url(path: str, token: str) -> str:
    base = os.getenv("ADMIN_AUTH_PUBLIC_BASE_URL", settings.frontend_origin).strip()
    if not base:
        raise AdminAuthDeliveryError("Admin auth public URL belum dikonfigurasi.")
    return f"{base.rstrip('/')}{path}?token={token}"


def send_admin_auth_email(*, recipient: str, subject: str, body: str) -> None:
    """Provider-neutral SMTP delivery. Secret values are never logged or returned."""
    host = os.getenv("ADMIN_AUTH_SMTP_HOST", "").strip()
    sender = os.getenv("ADMIN_AUTH_SMTP_FROM", "").strip()
    if not host or not sender:
        raise AdminAuthDeliveryError("Email auth belum dikonfigurasi.")

    try:
        port = int(os.getenv("ADMIN_AUTH_SMTP_PORT", "587"))
    except ValueError as exc:
        raise AdminAuthDeliveryError("Konfigurasi port email auth tidak valid.") from exc

    username = os.getenv("ADMIN_AUTH_SMTP_USERNAME", "").strip()
    password = os.getenv("ADMIN_AUTH_SMTP_PASSWORD", "")
    use_tls = os.getenv("ADMIN_AUTH_SMTP_STARTTLS", "true").strip().casefold() not in {
        "0",
        "false",
        "no",
        "off",
    }

    message = EmailMessage()
    message["From"] = sender
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)

    try:
        with smtplib.SMTP(host, port, timeout=10) as smtp:
            if use_tls:
                smtp.starttls()
            if username:
                smtp.login(username, password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        raise AdminAuthDeliveryError("Pengiriman email auth gagal.") from exc


def get_admin_auth_identity(
    db: Session,
    admin_user_id: int,
) -> AdminAuthIdentity | None:
    return db.scalar(
        select(AdminAuthIdentity).where(
            AdminAuthIdentity.admin_user_id == admin_user_id
        )
    )


def get_verified_identity_by_email(
    db: Session,
    email: str,
) -> AdminAuthIdentity | None:
    try:
        normalized = normalize_email(email)
    except ValueError:
        return None

    return db.scalar(
        select(AdminAuthIdentity).where(
            AdminAuthIdentity.email == normalized,
            AdminAuthIdentity.state == AdminAuthState.ACTIVE.value,
            AdminAuthIdentity.email_verified_at.is_not(None),
        )
    )


def _invalidate_open_challenges(
    db: Session,
    *,
    admin_user_id: int,
    purpose: AdminAuthChallengePurpose,
) -> None:
    now = utcnow()
    rows = db.scalars(
        select(AdminAuthChallenge).where(
            AdminAuthChallenge.admin_user_id == admin_user_id,
            AdminAuthChallenge.purpose == purpose.value,
            AdminAuthChallenge.consumed_at.is_(None),
        )
    ).all()
    for row in rows:
        row.consumed_at = now


def _create_challenge(
    db: Session,
    *,
    admin: AdminUser,
    purpose: AdminAuthChallengePurpose,
    target_email: str,
    ttl: timedelta,
) -> tuple[AdminAuthChallenge, str]:
    _invalidate_open_challenges(
        db,
        admin_user_id=admin.id,
        purpose=purpose,
    )
    raw_token = secrets.token_urlsafe(32)
    challenge = AdminAuthChallenge(
        admin_user_id=admin.id,
        purpose=purpose.value,
        target_email=target_email,
        token_hash=hash_challenge_token(raw_token),
        expires_at=utcnow() + ttl,
    )
    db.add(challenge)
    db.commit()
    db.refresh(challenge)
    return challenge, raw_token


def _disable_failed_delivery(db: Session, challenge: AdminAuthChallenge) -> None:
    challenge.consumed_at = utcnow()
    db.commit()


def request_owner_email_verification(
    db: Session,
    *,
    owner: AdminUser,
    email: str,
) -> AdminAuthIdentity:
    if owner.role != AdminRole.OWNER:
        raise PermissionError("OWNER required")

    normalized = normalize_email(email)
    conflict = db.scalar(
        select(AdminAuthIdentity).where(
            AdminAuthIdentity.email == normalized,
            AdminAuthIdentity.admin_user_id != owner.id,
        )
    )
    if conflict is not None:
        raise ValueError("Email sudah digunakan oleh identitas admin lain.")

    identity = get_admin_auth_identity(db, owner.id)
    if identity is None:
        identity = AdminAuthIdentity(
            admin_user_id=owner.id,
            email=normalized,
            state=AdminAuthState.PENDING.value,
        )
        db.add(identity)
    else:
        identity.email = normalized
        identity.state = AdminAuthState.PENDING.value
        identity.email_verified_at = None

    db.add(
        AuditLog(
            admin_user_id=owner.id,
            action="auth.owner_email_verification.request",
            resource_type="admin_auth_identity",
            resource_id=str(owner.id),
            description="OWNER meminta verifikasi email login production.",
        )
    )
    db.commit()
    db.refresh(identity)

    challenge, raw_token = _create_challenge(
        db,
        admin=owner,
        purpose=AdminAuthChallengePurpose.OWNER_EMAIL_VERIFY,
        target_email=normalized,
        ttl=CHALLENGE_TTL,
    )
    try:
        send_admin_auth_email(
            recipient=normalized,
            subject="Verifikasi email OWNER VIRALINMAS",
            body=(
                "Buka tautan berikut untuk memverifikasi email OWNER VIRALINMAS. "
                "Tautan ini berumur pendek dan hanya dapat digunakan sekali.\n\n"
                + _public_url("/verify-owner-email", raw_token)
            ),
        )
    except AdminAuthDeliveryError:
        _disable_failed_delivery(db, challenge)
        raise

    return identity


def _consume_challenge(
    db: Session,
    *,
    raw_token: str,
    purpose: AdminAuthChallengePurpose,
) -> AdminAuthChallenge:
    token_hash = hash_challenge_token(raw_token)
    now = utcnow()
    challenge = db.scalar(
        select(AdminAuthChallenge).where(
            AdminAuthChallenge.token_hash == token_hash,
            AdminAuthChallenge.purpose == purpose.value,
            AdminAuthChallenge.consumed_at.is_(None),
            AdminAuthChallenge.expires_at > now,
        )
    )
    if challenge is None:
        raise AdminAuthTokenError("Token tidak valid atau sudah kedaluwarsa.")
    challenge.consumed_at = now
    return challenge


def confirm_owner_email_verification(db: Session, raw_token: str) -> AdminAuthIdentity:
    challenge = _consume_challenge(
        db,
        raw_token=raw_token,
        purpose=AdminAuthChallengePurpose.OWNER_EMAIL_VERIFY,
    )
    admin = db.get(AdminUser, challenge.admin_user_id)
    identity = get_admin_auth_identity(db, challenge.admin_user_id)
    if (
        admin is None
        or admin.role != AdminRole.OWNER
        or identity is None
        or identity.email != challenge.target_email
    ):
        db.rollback()
        raise AdminAuthTokenError("Token tidak valid atau sudah kedaluwarsa.")

    now = utcnow()
    identity.state = AdminAuthState.ACTIVE.value
    identity.email_verified_at = now
    identity.approved_at = now
    db.add(
        AuditLog(
            admin_user_id=admin.id,
            action="auth.owner_email_verification.complete",
            resource_type="admin_auth_identity",
            resource_id=str(identity.id),
            description="Email login production OWNER berhasil diverifikasi.",
        )
    )
    db.commit()
    db.refresh(identity)
    return identity


def request_password_reset(db: Session, email: str) -> None:
    identity = get_verified_identity_by_email(db, email)
    if identity is None:
        return
    admin = db.get(AdminUser, identity.admin_user_id)
    if admin is None or not admin.is_active:
        return

    challenge, raw_token = _create_challenge(
        db,
        admin=admin,
        purpose=AdminAuthChallengePurpose.PASSWORD_RESET,
        target_email=identity.email,
        ttl=RESET_TTL,
    )
    try:
        send_admin_auth_email(
            recipient=identity.email,
            subject="Reset password VIRALINMAS",
            body=(
                "Buka tautan berikut untuk membuat password baru. "
                "Tautan ini berumur pendek dan hanya dapat digunakan sekali.\n\n"
                + _public_url("/reset-password", raw_token)
            ),
        )
    except AdminAuthDeliveryError:
        _disable_failed_delivery(db, challenge)
        raise


def confirm_password_reset(
    db: Session,
    *,
    raw_token: str,
    new_password: str,
) -> AdminUser:
    challenge = _consume_challenge(
        db,
        raw_token=raw_token,
        purpose=AdminAuthChallengePurpose.PASSWORD_RESET,
    )
    admin = db.get(AdminUser, challenge.admin_user_id)
    identity = get_admin_auth_identity(db, challenge.admin_user_id)
    if (
        admin is None
        or identity is None
        or identity.state != AdminAuthState.ACTIVE.value
        or identity.email_verified_at is None
        or identity.email != challenge.target_email
    ):
        db.rollback()
        raise AdminAuthTokenError("Token tidak valid atau sudah kedaluwarsa.")

    admin.password_hash = hash_password(new_password)
    now = utcnow()
    sessions = db.scalars(
        select(AdminSession).where(
            AdminSession.admin_user_id == admin.id,
            AdminSession.revoked_at.is_(None),
        )
    ).all()
    for session in sessions:
        session.revoked_at = now

    _invalidate_open_challenges(
        db,
        admin_user_id=admin.id,
        purpose=AdminAuthChallengePurpose.PASSWORD_RESET,
    )
    db.add(
        AuditLog(
            admin_user_id=admin.id,
            action="auth.password_reset.complete",
            resource_type="admin_user",
            resource_id=str(admin.id),
            description="Password admin direset melalui email terverifikasi; session lama dicabut.",
        )
    )
    db.commit()
    return admin
