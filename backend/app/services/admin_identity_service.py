import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.password import hash_password
from app.models import (
    ACTIVE_ADMIN_STATUS,
    ADMIN_APPROVAL_PURPOSE,
    ADMIN_INVITATION_PURPOSE,
    BASELINE_ADMIN_PERMISSIONS,
    EMAIL_VERIFICATION_PURPOSE,
    INVITED_ADMIN_STATUS,
    PASSWORD_RESET_PURPOSE,
    PENDING_ADMIN_STATUS,
    AdminAuthToken,
    AdminPermission,
    AdminRole,
    AdminSession,
    AdminUser,
    AuditLog,
)
from app.services.auth_email_service import (
    AuthEmailDeliveryError,
    auth_email_delivery_enabled,
    auth_public_base_url,
    send_auth_email,
)


class AdminIdentityError(ValueError):
    pass


def normalize_admin_email(value: str) -> str:
    email = value.strip().casefold()
    if (
        not email
        or len(email) > 320
        or " " in email
        or email.count("@") != 1
    ):
        raise AdminIdentityError("Format email tidak valid.")
    local, domain = email.split("@", 1)
    if not local or not domain or "." not in domain:
        raise AdminIdentityError("Format email tidak valid.")
    return email


def _token_hash(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _ttl_minutes(name: str, default: int) -> int:
    raw = os.getenv(name, str(default)).strip()
    try:
        value = int(raw)
    except ValueError as exc:
        raise AdminIdentityError(f"{name} tidak valid.") from exc
    if value < 5 or value > 1440:
        raise AdminIdentityError(f"{name} di luar batas aman.")
    return value


def _issue_token(
    db: Session,
    *,
    admin: AdminUser,
    purpose: str,
    ttl_minutes: int,
) -> str:
    now = datetime.now(timezone.utc)
    existing = db.scalars(
        select(AdminAuthToken).where(
            AdminAuthToken.admin_user_id == admin.id,
            AdminAuthToken.purpose == purpose,
            AdminAuthToken.used_at.is_(None),
        )
    ).all()
    for token in existing:
        token.used_at = now

    raw_token = secrets.token_urlsafe(48)
    db.add(
        AdminAuthToken(
            admin_user_id=admin.id,
            purpose=purpose,
            token_hash=_token_hash(raw_token),
            expires_at=now + timedelta(minutes=ttl_minutes),
        )
    )
    db.flush()
    return raw_token


def _valid_token(
    db: Session,
    *,
    raw_token: str,
    purpose: str,
) -> AdminAuthToken | None:
    if not raw_token or len(raw_token) > 512:
        return None
    now = datetime.now(timezone.utc)
    return db.scalar(
        select(AdminAuthToken).where(
            AdminAuthToken.token_hash == _token_hash(raw_token),
            AdminAuthToken.purpose == purpose,
            AdminAuthToken.used_at.is_(None),
            AdminAuthToken.expires_at > now,
        )
    )


def request_owner_email_verification(
    db: Session,
    *,
    owner: AdminUser,
    email: str,
) -> bool:
    if owner.role != AdminRole.OWNER:
        raise AdminIdentityError("Akses hanya untuk OWNER.")
    if not auth_email_delivery_enabled():
        raise AuthEmailDeliveryError("Auth email delivery belum dikonfigurasi.")

    normalized = normalize_admin_email(email)
    conflict = db.scalar(
        select(AdminUser.id).where(
            func.lower(AdminUser.email) == normalized,
            AdminUser.id != owner.id,
        )
    )
    if conflict is not None:
        raise AdminIdentityError("Email sudah digunakan akun lain.")

    if owner.email == normalized and owner.email_verified_at is not None:
        return False

    owner.email = normalized
    owner.email_verified_at = None
    raw_token = _issue_token(
        db,
        admin=owner,
        purpose=EMAIL_VERIFICATION_PURPOSE,
        ttl_minutes=_ttl_minutes("AUTH_EMAIL_VERIFICATION_TTL_MINUTES", 30),
    )
    url = f"{auth_public_base_url()}/verify-owner-email?token={raw_token}"

    try:
        send_auth_email(
            recipient=normalized,
            subject="Verifikasi email OWNER VIRALINMAS",
            text_body=(
                "Verifikasi email OWNER VIRALINMAS melalui tautan berikut. "
                "Tautan bersifat sekali pakai dan memiliki batas waktu.\n\n"
                f"{url}"
            ),
        )
    except Exception:
        db.rollback()
        raise

    db.add(
        AuditLog(
            admin_user_id=owner.id,
            action="auth.owner_email_verification.request",
            resource_type="admin_user",
            resource_id=str(owner.id),
            description="OWNER meminta verifikasi email.",
        )
    )
    db.commit()
    return True


def verify_owner_email(db: Session, *, raw_token: str) -> AdminUser | None:
    token = _valid_token(
        db,
        raw_token=raw_token,
        purpose=EMAIL_VERIFICATION_PURPOSE,
    )
    if token is None:
        return None

    admin = db.get(AdminUser, token.admin_user_id)
    if admin is None or admin.role != AdminRole.OWNER or not admin.email:
        return None

    now = datetime.now(timezone.utc)
    token.used_at = now
    admin.email_verified_at = now
    db.add(
        AuditLog(
            admin_user_id=admin.id,
            action="auth.owner_email_verified",
            resource_type="admin_user",
            resource_id=str(admin.id),
            description="Email OWNER berhasil diverifikasi.",
        )
    )
    db.commit()
    db.refresh(admin)
    return admin


def request_password_reset(db: Session, *, email: str) -> bool:
    """Issue and deliver a reset token without exposing account existence."""
    try:
        normalized = normalize_admin_email(email)
    except AdminIdentityError:
        return False

    admin = db.scalar(
        select(AdminUser).where(func.lower(AdminUser.email) == normalized)
    )
    if (
        admin is None
        or not admin.is_active
        or admin.email_verified_at is None
        or not auth_email_delivery_enabled()
    ):
        return False

    raw_token = _issue_token(
        db,
        admin=admin,
        purpose=PASSWORD_RESET_PURPOSE,
        ttl_minutes=_ttl_minutes("AUTH_PASSWORD_RESET_TTL_MINUTES", 20),
    )
    url = f"{auth_public_base_url()}/reset-password?token={raw_token}"

    try:
        send_auth_email(
            recipient=normalized,
            subject="Reset password VIRALINMAS",
            text_body=(
                "Gunakan tautan berikut untuk mengganti password VIRALINMAS. "
                "Tautan bersifat sekali pakai dan memiliki batas waktu.\n\n"
                f"{url}"
            ),
        )
    except AuthEmailDeliveryError:
        db.rollback()
        return False
    except Exception:
        db.rollback()
        return False

    db.add(
        AuditLog(
            admin_user_id=admin.id,
            action="auth.password_reset.request",
            resource_type="admin_user",
            resource_id=str(admin.id),
            description="Permintaan reset password dibuat.",
        )
    )
    db.commit()
    return True


def _audit(
    db: Session,
    *,
    admin_id: int,
    action: str,
    description: str,
) -> None:
    db.add(
        AuditLog(
            admin_user_id=admin_id,
            action=action,
            resource_type="admin_user",
            resource_id=str(admin_id),
            description=description,
        )
    )


def _grant_baseline_permissions(db: Session, *, admin_id: int) -> None:
    db.query(AdminPermission).filter(
        AdminPermission.admin_user_id == admin_id
    ).delete(synchronize_session=False)
    for permission in BASELINE_ADMIN_PERMISSIONS:
        db.add(
            AdminPermission(
                admin_user_id=admin_id,
                permission=permission,
            )
        )


def invite_admin(
    db: Session,
    *,
    owner: AdminUser,
    username: str,
    email: str,
) -> tuple[AdminUser, str]:
    """Create a PENDING ADMIN and issue a single-use invitation token.

    The invited ADMIN receives no privilege before activation: the account is
    created inactive with ``admin_status=PENDING`` and an empty permission
    set. Only ``approve_admin_invitation`` transitions PENDING to INVITED,
    and only ``activate_invited_admin`` transitions INVITED to ACTIVE with
    baseline grants. Raw tokens are returned once to the caller and only
    SHA-256 hashes are persisted, so invitation material is never stored,
    logged, or audited in plaintext.
    """
    if owner.role != AdminRole.OWNER:
        raise AdminIdentityError("Akses hanya untuk OWNER.")

    clean_username = username.strip()
    if not clean_username or len(clean_username) > 100:
        raise AdminIdentityError("Username ADMIN tidak valid.")
    normalized = normalize_admin_email(email)

    username_conflict = db.scalar(
        select(AdminUser.id).where(AdminUser.username == clean_username)
    )
    if username_conflict is not None:
        raise AdminIdentityError("Username sudah digunakan.")
    email_conflict = db.scalar(
        select(AdminUser.id).where(func.lower(AdminUser.email) == normalized)
    )
    if email_conflict is not None:
        raise AdminIdentityError("Email sudah digunakan akun lain.")

    admin = AdminUser(
        username=clean_username,
        password_hash=hash_password(secrets.token_urlsafe(32)),
        role=AdminRole.ADMIN,
        is_active=False,
        admin_status=PENDING_ADMIN_STATUS,
        email=normalized,
        email_verified_at=None,
    )
    db.add(admin)
    db.flush()

    raw_token = _issue_token(
        db,
        admin=admin,
        purpose=ADMIN_APPROVAL_PURPOSE,
        ttl_minutes=_ttl_minutes("AUTH_ADMIN_APPROVAL_TTL_MINUTES", 1440),
    )
    url = f"{auth_public_base_url()}/admin/approve?token={raw_token}"

    try:
        send_auth_email(
            recipient=auth_owner_notification_recipient(db, owner=owner),
            subject="Persetujuan ADMIN baru VIRALINMAS",
            text_body=(
                f"OWNER diminta menyetujui ADMIN baru '{clean_username}'. "
                "Tautan persetujuan bersifat sekali pakai dan memiliki batas waktu.\n\n"
                f"{url}"
            ),
        )
    except Exception:
        db.rollback()
        raise

    _audit(
        db,
        admin_id=admin.id,
        action="admin.invite.created",
        description=f"Undangan ADMIN dibuat: {clean_username}.",
    )
    db.commit()
    db.refresh(admin)
    return admin, raw_token


def auth_owner_notification_recipient(db: Session, *, owner: AdminUser) -> str:
    """Resolve the OWNER notification address without exposing account state."""
    current = db.get(AdminUser, owner.id) or owner
    if current.email and current.email_verified_at is not None:
        return current.email
    raise AuthEmailDeliveryError("Email OWNER terverifikasi belum tersedia.")


def approve_admin_invitation(db: Session, *, raw_token: str) -> AdminUser | None:
    """OWNER approval transitions PENDING to INVITED and issues invite token."""
    token = _valid_token(
        db,
        raw_token=raw_token,
        purpose=ADMIN_APPROVAL_PURPOSE,
    )
    if token is None:
        return None

    admin = db.get(AdminUser, token.admin_user_id)
    if (
        admin is None
        or admin.role != AdminRole.ADMIN
        or getattr(admin, "admin_status", ACTIVE_ADMIN_STATUS) != PENDING_ADMIN_STATUS
        or not admin.email
    ):
        return None

    now = datetime.now(timezone.utc)
    token.used_at = now
    admin.admin_status = INVITED_ADMIN_STATUS

    raw_token = _issue_token(
        db,
        admin=admin,
        purpose=ADMIN_INVITATION_PURPOSE,
        ttl_minutes=_ttl_minutes("AUTH_ADMIN_INVITATION_TTL_MINUTES", 1440),
    )
    url = f"{auth_public_base_url()}/admin/activate?token={raw_token}"

    try:
        send_auth_email(
            recipient=admin.email,
            subject="Undangan ADMIN VIRALINMAS",
            text_body=(
                "Undangan ADMIN VIRALINMAS telah disetujui OWNER. "
                "Tautan aktivasi bersifat sekali pakai dan memiliki batas waktu.\n\n"
                f"{url}"
            ),
        )
    except Exception:
        db.rollback()
        return None

    _audit(
        db,
        admin_id=admin.id,
        action="admin.invite.approved",
        description="Undangan ADMIN disetujui OWNER.",
    )
    db.commit()
    db.refresh(admin)
    return admin


def activate_invited_admin(
    db: Session,
    *,
    raw_token: str,
    new_password: str,
) -> AdminUser | None:
    """Email verification + set password transitions INVITED to ACTIVE."""
    token = _valid_token(
        db,
        raw_token=raw_token,
        purpose=ADMIN_INVITATION_PURPOSE,
    )
    if token is None:
        return None

    admin = db.get(AdminUser, token.admin_user_id)
    if (
        admin is None
        or admin.role != AdminRole.ADMIN
        or admin.is_active is not False
        or getattr(admin, "admin_status", None) != INVITED_ADMIN_STATUS
        or not admin.email
    ):
        return None
    if len(new_password) < 12 or len(new_password) > 255:
        return None

    now = datetime.now(timezone.utc)
    admin.password_hash = hash_password(new_password)
    admin.email_verified_at = now
    admin.admin_status = ACTIVE_ADMIN_STATUS
    admin.is_active = True
    token.used_at = now
    _grant_baseline_permissions(db, admin_id=admin.id)

    _audit(
        db,
        admin_id=admin.id,
        action="admin.invite.activated",
        description="ADMIN diaktivasi melalui verifikasi email dan password baru.",
    )
    db.commit()
    db.refresh(admin)
    return admin


def reset_password(
    db: Session,
    *,
    raw_token: str,
    new_password: str,
) -> AdminUser | None:
    token = _valid_token(
        db,
        raw_token=raw_token,
        purpose=PASSWORD_RESET_PURPOSE,
    )
    if token is None:
        return None

    admin = db.get(AdminUser, token.admin_user_id)
    if admin is None or not admin.is_active or admin.email_verified_at is None:
        return None

    now = datetime.now(timezone.utc)
    admin.password_hash = hash_password(new_password)
    token.used_at = now

    other_tokens = db.scalars(
        select(AdminAuthToken).where(
            AdminAuthToken.admin_user_id == admin.id,
            AdminAuthToken.purpose == PASSWORD_RESET_PURPOSE,
            AdminAuthToken.id != token.id,
            AdminAuthToken.used_at.is_(None),
        )
    ).all()
    for other in other_tokens:
        other.used_at = now

    sessions = db.scalars(
        select(AdminSession).where(
            AdminSession.admin_user_id == admin.id,
            AdminSession.revoked_at.is_(None),
        )
    ).all()
    for session in sessions:
        session.revoked_at = now

    db.add(
        AuditLog(
            admin_user_id=admin.id,
            action="auth.password_reset.complete",
            resource_type="admin_user",
            resource_id=str(admin.id),
            description="Password diganti melalui token reset; session lama dicabut.",
        )
    )
    db.commit()
    db.refresh(admin)
    return admin
