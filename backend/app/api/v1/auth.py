from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.schemas.auth import AuthUser, LoginData, LoginRequest
from app.schemas.common import ApiResponse
from app.services.auth_service import login_admin, logout_admin
from app.auth.session import get_current_admin
from app.models import AdminUser
from app.auth.rbac import require_owner

router = APIRouter(
    prefix="/auth",
    tags=["auth"],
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
            user=AuthUser(
                id=admin.id,
                username=admin.username,
                role=admin.role.name,
            ),
            expires_at=expires_at,
        )
    )

@router.get("/me", response_model=ApiResponse[AuthUser])
def me(
    current_admin: AdminUser = Depends(get_current_admin),
) -> ApiResponse[AuthUser]:
    return ApiResponse(
        data=AuthUser(
            id=current_admin.id,
            username=current_admin.username,
            role=current_admin.role.name,
        )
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