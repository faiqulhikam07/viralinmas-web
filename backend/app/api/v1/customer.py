from collections.abc import Callable
from datetime import datetime, timezone

from fastapi import (
    APIRouter,
    Cookie,
    Depends,
    HTTPException,
    Query,
    Request,
    Response,
    status,
)
from fastapi.responses import StreamingResponse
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
    SourceEntitlementStatus,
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
    CustomerRentalEntitlementData,
    CustomerSourceEntitlementData,
    CustomerSourceReleaseData,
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
    hash_customer_telegram_challenge,
)
from app.services.customer_telegram_rate_limit import (
    RATE_LIMITED_DETAIL,
    CustomerTelegramRateLimitedError,
    charge_login_exchange_budget,
    charge_login_request_budget,
    charge_login_status_budget,
)
from app.services.source_artifact_storage import (
    SourceArtifactStorage,
    get_source_artifact_storage,
)
from app.services import rental_entitlement_service as rental_entitlements
from app.services import source_delivery_service as source_delivery


router = APIRouter(prefix="/customer", tags=["customer"])


# AUTH-011: the customer Telegram login surfaces are unauthenticated by design,
# so an exhausted budget is reported with one generic message. It never reveals
# whether a challenge, proof, or identity exists.
def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _throttle_guard(charge: Callable[[], None]) -> None:
    """Fail closed when a customer Telegram login budget is exhausted."""
    try:
        charge()
    except CustomerTelegramRateLimitedError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=RATE_LIMITED_DETAIL,
        ) from exc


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
                duration_days=item.duration_days,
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


def _customer_source_entitlement_data(
    db: Session,
    entitlement,
    *,
    customer_id: int,
    storage_available: bool,
) -> CustomerSourceEntitlementData:
    chain = source_delivery.get_canonical_customer_entitlement_chain(
        db,
        customer_id=customer_id,
        entitlement_id=entitlement.id,
    )
    if chain is None:
        raise HTTPException(status_code=503, detail="Entitlement belum tersedia.")
    _, purchase, order, item = chain
    releases = source_delivery.list_available_entitlement_releases(
        db, entitlement=entitlement
    )
    can_download = (
        storage_available
        and entitlement.status is SourceEntitlementStatus.ACTIVE
    )
    return CustomerSourceEntitlementData(
        entitlement_reference=entitlement.entitlement_reference,
        purchase_reference=purchase.purchase_reference,
        order_reference=order.order_reference,
        product_slug=item.product_slug,
        product_name=item.product_name,
        plan_slug=item.plan_slug,
        plan_name=item.plan_name,
        offer_slug=item.offer_slug,
        offer_name=item.offer_name,
        entitlement_type=entitlement.entitlement_type,
        entitlement_status=entitlement.status,
        purchase_status=purchase.status,
        purchased_at=purchase.purchased_at,
        granted_at=entitlement.granted_at,
        releases=[
            CustomerSourceReleaseData(
                release_reference=release.release_reference,
                version=release.version,
                status=release.status,
                released_at=release.released_at,
                checksum_sha256=release.checksum_sha256,
                download_available=can_download,
                download_url=(
                    "/api/v1/customer/entitlements/"
                    f"{entitlement.entitlement_reference}/releases/"
                    f"{release.release_reference}/download"
                    if can_download
                    else None
                ),
            )
            for release in releases
        ],
    )


def _customer_rental_entitlement_data(
    db: Session,
    entitlement,
    *,
    customer_id: int,
) -> CustomerRentalEntitlementData:
    chain = rental_entitlements.get_canonical_customer_rental_chain(
        db,
        customer_id=customer_id,
        entitlement_id=entitlement.id,
    )
    if chain is None:
        raise HTTPException(
            status_code=503,
            detail="Rental entitlement belum tersedia.",
        )
    _, purchase, order, item = chain
    return CustomerRentalEntitlementData(
        entitlement_reference=entitlement.entitlement_reference,
        purchase_reference=purchase.purchase_reference,
        order_reference=order.order_reference,
        product_slug=item.product_slug,
        product_name=item.product_name,
        plan_slug=item.plan_slug,
        plan_name=item.plan_name,
        offer_slug=item.offer_slug,
        offer_name=item.offer_name,
        entitlement_status=rental_entitlements.effective_rental_status(entitlement),
        duration_days=entitlement.duration_days,
        purchased_at=purchase.purchased_at,
        starts_at=entitlement.starts_at,
        expires_at=entitlement.expires_at,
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


@router.get(
    "/entitlements",
    response_model=ApiResponse[list[CustomerSourceEntitlementData]],
)
def list_my_source_entitlements(
    db: Session = Depends(get_db),
    current_customer: Customer = Depends(get_current_customer),
    storage: SourceArtifactStorage | None = Depends(get_source_artifact_storage),
) -> ApiResponse[list[CustomerSourceEntitlementData]]:
    entitlements = source_delivery.list_customer_source_entitlements(
        db, customer_id=current_customer.id
    )
    return ApiResponse(
        data=[
            _customer_source_entitlement_data(
                db,
                entitlement,
                customer_id=current_customer.id,
                storage_available=storage is not None,
            )
            for entitlement in entitlements
        ]
    )


@router.get(
    "/entitlements/{entitlement_reference}",
    response_model=ApiResponse[CustomerSourceEntitlementData],
)
def get_my_source_entitlement(
    entitlement_reference: str,
    db: Session = Depends(get_db),
    current_customer: Customer = Depends(get_current_customer),
    storage: SourceArtifactStorage | None = Depends(get_source_artifact_storage),
) -> ApiResponse[CustomerSourceEntitlementData]:
    entitlement = source_delivery.get_customer_source_entitlement(
        db,
        customer_id=current_customer.id,
        entitlement_reference=entitlement_reference,
    )
    if entitlement is None:
        raise HTTPException(status_code=404, detail="Entitlement tidak ditemukan.")
    return ApiResponse(
        data=_customer_source_entitlement_data(
            db,
            entitlement,
            customer_id=current_customer.id,
            storage_available=storage is not None,
        )
    )


@router.get(
    "/entitlements/{entitlement_reference}/releases/{release_reference}/download",
    response_model=None,
)
def download_my_source_release(
    entitlement_reference: str,
    release_reference: str,
    db: Session = Depends(get_db),
    current_customer: Customer = Depends(get_current_customer),
    storage: SourceArtifactStorage | None = Depends(get_source_artifact_storage),
) -> Response:
    owned = source_delivery.get_owned_active_release(
        db,
        customer_id=current_customer.id,
        entitlement_reference=entitlement_reference,
        release_reference=release_reference,
    )
    if owned is None:
        raise HTTPException(status_code=404, detail="Release tidak ditemukan.")
    _, release = owned
    if storage is None:
        raise HTTPException(
            status_code=503,
            detail="Penyimpanan artifact belum dikonfigurasi.",
        )
    try:
        download = storage.open_download(
            artifact_reference=release.artifact_reference,
            checksum_sha256=release.checksum_sha256,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Artifact belum dapat diunduh.",
        ) from exc

    safe_version = "".join(
        character
        for character in release.version
        if character.isalnum() or character in {".", "_", "-"}
    )
    headers = {
        "Cache-Control": "private, no-store",
        "Content-Disposition": (
            'attachment; filename="viralinmas-source-'
            f"{safe_version or release.release_reference}.zip\""
        ),
        "X-Content-Type-Options": "nosniff",
    }
    if download.content_length is not None and download.content_length >= 0:
        headers["Content-Length"] = str(download.content_length)
    return StreamingResponse(
        download.chunks,
        media_type="application/zip",
        headers=headers,
    )


@router.get(
    "/rentals",
    response_model=ApiResponse[list[CustomerRentalEntitlementData]],
)
def list_my_rental_entitlements(
    db: Session = Depends(get_db),
    current_customer: Customer = Depends(get_current_customer),
) -> ApiResponse[list[CustomerRentalEntitlementData]]:
    entitlements = rental_entitlements.list_customer_rental_entitlements(
        db,
        customer_id=current_customer.id,
    )
    return ApiResponse(
        data=[
            _customer_rental_entitlement_data(
                db,
                entitlement,
                customer_id=current_customer.id,
            )
            for entitlement in entitlements
        ]
    )


@router.get(
    "/rentals/{entitlement_reference}",
    response_model=ApiResponse[CustomerRentalEntitlementData],
)
def get_my_rental_entitlement(
    entitlement_reference: str,
    db: Session = Depends(get_db),
    current_customer: Customer = Depends(get_current_customer),
) -> ApiResponse[CustomerRentalEntitlementData]:
    entitlement = rental_entitlements.get_customer_rental_entitlement(
        db,
        customer_id=current_customer.id,
        entitlement_reference=entitlement_reference,
    )
    if entitlement is None:
        raise HTTPException(
            status_code=404,
            detail="Rental entitlement tidak ditemukan.",
        )
    return ApiResponse(
        data=_customer_rental_entitlement_data(
            db,
            entitlement,
            customer_id=current_customer.id,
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
    response.delete_cookie(
        key=CUSTOMER_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
    )
    return ApiResponse(data={"message": "Logout customer berhasil."})


@router.post(
    "/auth/telegram/request",
    response_model=ApiResponse[TelegramLoginRequestData],
)
def request_telegram_login(
    request: Request,
    response: Response,
    _payload: TelegramLoginRequestInput | None = None,
    db: Session = Depends(get_db),
) -> ApiResponse[TelegramLoginRequestData]:
    _throttle_guard(
        lambda: charge_login_request_budget(db, ip_address=_client_ip(request))
    )
    _, challenge, expires_at = create_customer_telegram_login_request(db)
    response.headers["Cache-Control"] = "no-store"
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
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> ApiResponse[TelegramLoginStatusData]:
    challenge_hash = hash_customer_telegram_challenge(challenge)
    _throttle_guard(
        lambda: charge_login_status_budget(
            db,
            ip_address=_client_ip(request),
            challenge_hash=challenge_hash,
        )
    )
    login_request = db.scalar(
        select(CustomerTelegramLoginRequest).where(
            CustomerTelegramLoginRequest.challenge_hash == challenge_hash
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
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> ApiResponse[TelegramLoginExchangeData]:
    # The budget is charged before any challenge lookup so a throttled caller
    # cannot use the response class to learn whether a challenge exists.
    _throttle_guard(
        lambda: charge_login_exchange_budget(
            db,
            ip_address=_client_ip(request),
            challenge_hash=hash_customer_telegram_challenge(payload.challenge),
        )
    )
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
    response.headers["Cache-Control"] = "no-store"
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
