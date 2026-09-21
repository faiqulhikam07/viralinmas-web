from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.auth.customer_session import (
    CUSTOMER_COOKIE_NAME,
    get_current_customer,
)
from app.core.config import settings
from app.db.session import get_db
from app.models import Customer
from app.schemas.common import ApiResponse
from app.schemas.customer import CustomerData
from app.schemas.customer_auth import (
    TelegramLoginExchangeData,
    TelegramLoginExchangeRequest,
    TelegramLoginRequestData,
    TelegramLoginRequestInput,
)
from app.services.customer_session_service import revoke_customer_session
from app.services.customer_telegram_login_service import (
    CustomerTelegramLoginInactiveCustomerError,
    CustomerTelegramLoginRequestConflictError,
    CustomerTelegramLoginRequestExpiredError,
    CustomerTelegramLoginRequestNotFoundError,
    CustomerTelegramLoginRequestNotReadyError,
    create_customer_telegram_login_request,
    exchange_customer_telegram_login_request,
)


router = APIRouter(prefix="/customer", tags=["customer"])


def _customer_data(customer: Customer) -> CustomerData:
    return CustomerData(
        id=customer.id,
        telegram_user_id=customer.telegram_user_id,
        telegram_username=customer.telegram_username,
        email=customer.email,
        is_active=customer.is_active,
        created_at=customer.created_at,
        updated_at=customer.updated_at,
    )


@router.get("/me", response_model=ApiResponse[CustomerData])
def me(
    current_customer: Customer = Depends(get_current_customer),
) -> ApiResponse[CustomerData]:
    return ApiResponse(data=_customer_data(current_customer))


@router.post("/auth/logout", response_model=ApiResponse[dict[str, str]])
def logout(
    response: Response,
    current_customer: Customer = Depends(get_current_customer),
    session_token: str | None = Cookie(
        default=None,
        alias=CUSTOMER_COOKIE_NAME,
    ),
    db: Session = Depends(get_db),
) -> ApiResponse[dict[str, str]]:
    if session_token:
        revoke_customer_session(
            db,
            customer_id=current_customer.id,
            session_token=session_token,
        )
    response.delete_cookie(key=CUSTOMER_COOKIE_NAME, path="/")
    return ApiResponse(data={"message": "Logout customer berhasil."})


@router.post(
    "/auth/telegram/request",
    response_model=ApiResponse[TelegramLoginRequestData],
)
def request_telegram_login(
    _payload: TelegramLoginRequestInput | None = None,
    db: Session = Depends(get_db),
) -> ApiResponse[TelegramLoginRequestData]:
    _, challenge, expires_at = create_customer_telegram_login_request(db)
    return ApiResponse(
        data=TelegramLoginRequestData(
            challenge=challenge,
            start_parameter=challenge,
            expires_at=expires_at,
        )
    )


@router.post(
    "/auth/telegram/exchange",
    response_model=ApiResponse[TelegramLoginExchangeData],
)
def exchange_telegram_login(
    payload: TelegramLoginExchangeRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> ApiResponse[TelegramLoginExchangeData]:
    try:
        customer, session, session_token, expires_at = (
            exchange_customer_telegram_login_request(db, payload.challenge)
        )
    except CustomerTelegramLoginRequestNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Login request tidak ditemukan.",
        )
    except CustomerTelegramLoginRequestExpiredError:
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Login request sudah kedaluwarsa.",
        )
    except (
        CustomerTelegramLoginRequestNotReadyError,
        CustomerTelegramLoginRequestConflictError,
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Login request tidak dapat ditukar.",
        )
    except CustomerTelegramLoginInactiveCustomerError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Akun customer tidak aktif.",
        )
    response.set_cookie(
        key=CUSTOMER_COOKIE_NAME,
        value=session_token,
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
        max_age=settings.customer_session_ttl_hours * 60 * 60,
        path="/",
    )
    return ApiResponse(
        data=TelegramLoginExchangeData(
            customer=CustomerData(
                id=customer.id,
                telegram_user_id=customer.telegram_user_id,
                telegram_username=customer.telegram_username,
                email=customer.email,
                is_active=customer.is_active,
                created_at=customer.created_at,
                updated_at=customer.updated_at,
            ),
            expires_at=expires_at,
        )
    )
