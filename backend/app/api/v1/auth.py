from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.rbac import effective_admin_permissions, require_owner
from app.auth.session import COOKIE_NAME, get_current_admin, hash_session_token
from app.core.config import settings
from app.db.session import get_db
from app.models import AdminSession, AdminUser
from app.schemas.auth import (
    AdminSessionInfo,
    AdminSessionsData,
    AuthTokenRequest,
    AuthUser,
    LoginData,
    LoginRequest,
    OwnerEmailVerificationRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RevokeSessionRequest,
)
from app.schemas.common import ApiResponse
from app.services.admin_identity_service import (
    AdminIdentityError,
    request_owner_email_verification,
    request_password_reset,
    reset_password,
    verify_owner_email,
)
from app.services.auth_email_service import AuthEmailDeliveryError
from app.services.auth_service import (
    get_admin_sessions,
    login_admin,
    logout_admin,
    revoke_admin_session,
    revoke_all_other_sessions,
    verify_sensitive_action_password,
)

router = APIRouter(
    prefix="/auth",
    tags=["auth"],
)


def _safe_user_agent(value: str | None) -> str | None:
    """Return bounded display-only user-agent metadata without control chars."""
    if not value:
        return None
    cleaned = "".join(ch for ch in value if ch >= " " and ch != "\x7f").strip()
    return cleaned[:256] or None


def _auth_user(db: Session, admin: AdminUser) -> AuthUser:
    return AuthUser(
        id=admin.id,
        username=admin.username,
        role=admin.role.name,
        permissions=effective_admin_permissions(db, admin),
        email=getattr(admin, "email", None),
        email_verified=getattr(admin, "email_verified_at", None) is not None,
    )


@router.post("/login", response_model=ApiResponse[LoginData])
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> ApiResponse[LoginData]:
    ip_address = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")

    result = login_admin(
        db=db,
        username=payload.username,
        password=payload.password,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    if result is None:
        # Preserve the existing generic response so account/identifier validity
        # cannot be inferred and historical clients/tests keep the same contract.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Username atau password salah.",
        )

    admin, session_token, expires_at = result

    response.set_cookie(
        key="viralinmas_session",
        value=session_token,
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
        max_age=12 * 60 * 60,
        path="/",
    )

    return ApiResponse(
        data=LoginData(
            user=_auth_user(db, admin),
            expires_at=expires_at,
        )
    )


@router.get("/me", response_model=ApiResponse[AuthUser])
def me(
    current_admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[AuthUser]:
    return ApiResponse(data=_auth_user(db, current_admin))


@router.post("/owner-email/request-verification", response_model=ApiResponse[dict])
def owner_email_request_verification(
    payload: OwnerEmailVerificationRequest,
    request: Request,
    owner: AdminUser = Depends(require_owner),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    # Fresh re-auth occurs before changing identity material. The current
    # password is never stored or attached to audit metadata.
    if not verify_sensitive_action_password(
        db=db,
        admin=owner,
        password=payload.owner_password,
        ip_address=request.client.host if request.client else None,
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Konfirmasi password OWNER gagal.",
        )

    try:
        issued = request_owner_email_verification(
            db,
            owner=owner,
            email=payload.email,
        )
    except AdminIdentityError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except AuthEmailDeliveryError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Layanan verifikasi email belum tersedia.",
        ) from exc

    return ApiResponse(
        data={
            "message": (
                "Link verifikasi email telah dikirim."
                if issued
                else "Email OWNER sudah terverifikasi."
            )
        }
    )


@router.post("/owner-email/verify", response_model=ApiResponse[dict])
def owner_email_verify(
    payload: AuthTokenRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    owner = verify_owner_email(db, raw_token=payload.token)
    if owner is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token verifikasi tidak valid atau sudah kedaluwarsa.",
        )
    return ApiResponse(data={"message": "Email OWNER berhasil diverifikasi."})


@router.post("/password-reset/request", response_model=ApiResponse[dict])
def password_reset_request(
    payload: PasswordResetRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    # Never disclose whether the address exists, is verified, or whether the
    # email provider is enabled. Provider failures stay behind this same reply.
    request_password_reset(db, email=payload.email)
    return ApiResponse(
        data={
            "message": (
                "Jika email terdaftar dan memenuhi syarat, link reset password akan dikirim."
            )
        }
    )


@router.post("/password-reset/confirm", response_model=ApiResponse[dict])
def password_reset_confirm(
    payload: PasswordResetConfirmRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    admin = reset_password(
        db,
        raw_token=payload.token,
        new_password=payload.new_password,
    )
    if admin is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token reset tidak valid atau sudah kedaluwarsa.",
        )
    return ApiResponse(
        data={
            "message": "Password berhasil diganti. Silakan login kembali.",
        }
    )


@router.post("/logout", response_model=ApiResponse[dict])
def logout(
    request: Request,
    response: Response,
    current_admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    session_token = request.cookies.get("viralinmas_session")

    if session_token:
        logout_admin(
            db=db,
            admin=current_admin,
            session_token=session_token,
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
        )

    response.delete_cookie(
        key="viralinmas_session",
        path="/",
    )

    return ApiResponse(
        data={
            "message": "Logout berhasil.",
        }
    )


@router.get("/owner-check", response_model=ApiResponse[dict])
def owner_check(
    current_admin: AdminUser = Depends(require_owner),
) -> ApiResponse[dict]:
    return ApiResponse(
        data={
            "message": "Akses OWNER berhasil.",
            "username": current_admin.username,
            "role": current_admin.role.name,
        }
    )


@router.get("/sessions", response_model=ApiResponse[AdminSessionsData])
def list_sessions(
    request: Request,
    current_admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[AdminSessionsData]:
    """List active sessions owned by the current admin."""
    sessions = get_admin_sessions(db, current_admin)

    current_token = request.cookies.get(COOKIE_NAME)
    current_token_hash = hash_session_token(current_token) if current_token else None
    current_session_id = None

    if current_token_hash:
        current_session = db.scalar(
            select(AdminSession).where(
                AdminSession.token_hash == current_token_hash,
                AdminSession.admin_user_id == current_admin.id,
                AdminSession.revoked_at.is_(None),
            )
        )
        if current_session:
            current_session_id = current_session.id

    session_data = []
    for session in sessions:
        session_data.append(
            AdminSessionInfo(
                id=session.id,
                ip_address=session.ip_address,
                user_agent=_safe_user_agent(session.user_agent),
                expires_at=session.expires_at,
                last_seen_at=session.last_seen_at,
                revoked_at=session.revoked_at,
                created_at=session.created_at,
                is_current=session.id == current_session_id,
            )
        )

    return ApiResponse(
        data=AdminSessionsData(
            sessions=session_data,
            current_session_id=current_session_id,
        )
    )


@router.post("/sessions/revoke", response_model=ApiResponse[dict])
def revoke_session(
    request: Request,
    payload: RevokeSessionRequest,
    current_admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    """Revoke a specific session by ID (must be owned by current admin)."""
    success = revoke_admin_session(
        db=db,
        admin=current_admin,
        session_id=payload.session_id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session tidak ditemukan atau sudah dicabut.",
        )

    return ApiResponse(
        data={"message": "Session berhasil dicabut."}
    )


@router.post("/sessions/revoke-all-others", response_model=ApiResponse[dict])
def revoke_all_others(
    request: Request,
    current_admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    """Revoke all other sessions for the current admin, keeping the current one."""
    current_token = request.cookies.get(COOKIE_NAME)

    if not current_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Session saat ini tidak valid.",
        )

    revoked_count = revoke_all_other_sessions(
        db=db,
        admin=current_admin,
        current_session_token=current_token,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )

    return ApiResponse(
        data={
            "message": f"Berhasil mencabut {revoked_count} session lain.",
            "revoked_count": revoked_count,
        }
    )
