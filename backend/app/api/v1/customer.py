import hashlib
from datetime import datetime, timezone

from fastapi import APIRouter, Cookie, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.customer_session import (
    CUSTOMER_COOKIE_NAME,
    get_current_customer,
)
from app.core.config import settings
from app.db.session import get_db
from app.models import (
    CommerceOrderStatus,
    CommercePaymentStatus,
    Customer,
    CustomerTelegramLoginRequest,
)
from app.schemas.common import ApiResponse
from app.schemas.customer import CustomerData
from app.schemas.customer_auth import (
    TelegramLoginExchangeData,
    TelegramLoginExchangeRequest,
    TelegramLoginRequestData,
    TelegramLoginRequestInput,
    TelegramLoginStatusData,
)
from app.schemas.customer_commerce import (
    CustomerOrderData,
    CustomerOrderItemData,
    CustomerPaymentData,
)
from app.services import commerce_order_service as order_service
from app.services import commerce_payment_service as payment_service
from app.services.commerce_order_service import get_order_items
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


def _customer_order_data(
    db: Session, order, *, with_items: bool
) -> CustomerOrderData:
    items = (
        [
            CustomerOrderItemData(
                product_slug=item.product_slug,
                plan_slug=item.plan_slug,
                offer_slug=item.offer_slug,
                product_name=item.product_name,
                plan_name=item.plan_name,
                offer_name=item.offer_name,
                offer_type=item.offer_type,
                quantity=item.quantity,
                unit_amount=item.unit_amount,
                line_total=item.line_total,
            )
            for item in get_order_items(db, order.id)
        ]
        if with_items
        else []
    )
    return CustomerOrderData(
        order_reference=order.order_reference,
        status=order.status,
        currency=order.currency,
        subtotal_amount=order.subtotal_amount,
        total_amount=order.total_amount,
        submitted_at=order.submitted_at,
        cancelled_at=order.cancelled_at,
        created_at=order.created_at,
        updated_at=order.updated_at,
        items=items,
    )


def _customer_payment_data(
    db: Session, payment, *, order_reference: str | None = None
) -> CustomerPaymentData:
    reference = order_reference
    if reference is None:
        order = order_service.get_order(db, payment.order_id)
        reference = order.order_reference if order is not None else ""
    return CustomerPaymentData(
        payment_reference=payment.payment_reference,
        order_reference=reference,
        provider_code=payment.provider_code,
        amount=payment.amount,
        currency=payment.currency,
        status=payment.status,
        expires_at=payment.expires_at,
        paid_at=payment.paid_at,
        cancelled_at=payment.cancelled_at,
        created_at=payment.created_at,
        updated_at=payment.updated_at,
    )


@router.get(
    "/orders",
    response_model=ApiResponse[list[CustomerOrderData]],
)
def list_my_orders(
    status: CommerceOrderStatus | None = Query(default=None),
    db: Session = Depends(get_db),
    current_customer: Customer = Depends(get_current_customer),
) -> ApiResponse[list[CustomerOrderData]]:
    orders = order_service.list_customer_orders(
        db, customer_id=current_customer.id, status=status
    )
    return ApiResponse(
        data=[
            _customer_order_data(db, order, with_items=False) for order in orders
        ]
    )


@router.get(
    "/orders/{order_reference}",
    response_model=ApiResponse[CustomerOrderData],
)
def get_my_order(
    order_reference: str,
    db: Session = Depends(get_db),
    current_customer: Customer = Depends(get_current_customer),
) -> ApiResponse[CustomerOrderData]:
    order = order_service.get_customer_order_by_reference(
        db,
        customer_id=current_customer.id,
        order_reference=order_reference,
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order tidak ditemukan.")
    return ApiResponse(data=_customer_order_data(db, order, with_items=True))


@router.get(
    "/payments",
    response_model=ApiResponse[list[CustomerPaymentData]],
)
def list_my_payments(
    status: CommercePaymentStatus | None = Query(default=None),
    order_reference: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_customer: Customer = Depends(get_current_customer),
) -> ApiResponse[list[CustomerPaymentData]]:
    payments = payment_service.list_customer_payments(
        db,
        customer_id=current_customer.id,
        status=status,
        order_reference=order_reference,
    )
    owned_orders = order_service.list_customer_orders(
        db, customer_id=current_customer.id
    )
    by_order_id = {order.id: order.order_reference for order in owned_orders}
    return ApiResponse(
        data=[
            _customer_payment_data(
                db, payment, order_reference=by_order_id.get(payment.order_id, "")
            )
            for payment in payments
        ]
    )


@router.get(
    "/payments/{payment_reference}",
    response_model=ApiResponse[CustomerPaymentData],
)
def get_my_payment(
    payment_reference: str,
    db: Session = Depends(get_db),
    current_customer: Customer = Depends(get_current_customer),
) -> ApiResponse[CustomerPaymentData]:
    payment = payment_service.get_customer_payment_by_reference(
        db,
        customer_id=current_customer.id,
        payment_reference=payment_reference,
    )
    if payment is None:
        raise HTTPException(status_code=404, detail="Payment tidak ditemukan.")
    order = order_service.get_order(db, payment.order_id)
    return ApiResponse(
        data=_customer_payment_data(
            db,
            payment,
            order_reference=order.order_reference if order is not None else "",
        )
    )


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


@router.get(
    "/auth/telegram/status",
    response_model=ApiResponse[TelegramLoginStatusData],
)
def telegram_login_status(
    challenge: str,
    response: Response,
    db: Session = Depends(get_db),
) -> ApiResponse[TelegramLoginStatusData]:
    login_request = db.scalar(
        select(CustomerTelegramLoginRequest).where(
            CustomerTelegramLoginRequest.challenge_hash
            == hashlib.sha256(challenge.encode("utf-8")).hexdigest()
        )
    )
    if login_request is None:
        raise HTTPException(status_code=404, detail="Login request tidak ditemukan.")
    expires_at = login_request.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        data=TelegramLoginStatusData(
            status=(
                "EXPIRED"
                if expires_at <= datetime.now(timezone.utc)
                else login_request.status.value
            ),
            expires_at=login_request.expires_at,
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
