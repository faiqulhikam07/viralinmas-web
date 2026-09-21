from fastapi import APIRouter, Cookie, Depends, Response
from sqlalchemy.orm import Session

from app.auth.customer_session import (
    CUSTOMER_COOKIE_NAME,
    get_current_customer,
)
from app.db.session import get_db
from app.models import Customer
from app.schemas.common import ApiResponse
from app.schemas.customer import CustomerData
from app.services.customer_session_service import revoke_customer_session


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
