from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.auth.rbac import require_admin_or_owner, require_owner
from app.auth.reauth import require_fresh_owner_password
from app.db.session import get_db
from app.models import AdminUser, CommerceOrderStatus, Customer
from app.schemas.common import ApiResponse
from app.schemas.commerce_order import (
    OrderCreate,
    OrderCreateData,
    OrderCustomerSummary,
    OrderData,
    OrderItemData,
    OrderTransitionRequest,
)
from app.services import commerce_order_service as service
from app.services.commerce_order_service import (
    OrderConflictError,
    OrderNotFoundError,
)


router = APIRouter(
    prefix="/commerce/orders",
    tags=["commerce-orders"],
)


def _order_data(
    db: Session, order, *, with_items: bool
) -> OrderData:
    customer = db.get(Customer, order.customer_id)
    items = (
        [
            OrderItemData(
                id=item.id,
                product_id=item.product_id,
                plan_id=item.plan_id,
                offer_id=item.offer_id,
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
            for item in service.get_order_items(db, order.id)
        ]
        if with_items
        else []
    )
    return OrderData(
        id=order.id,
        order_reference=order.order_reference,
        customer=OrderCustomerSummary(
            id=customer.id,
            telegram_user_id=customer.telegram_user_id,
            telegram_username=customer.telegram_username,
        ),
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


@router.get(
    "",
    response_model=ApiResponse[list[OrderData]],
)
def list_orders(
    customer_id: int | None = Query(default=None, gt=0),
    status: CommerceOrderStatus | None = Query(default=None),
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
):
    return ApiResponse(
        data=[
            _order_data(db, order, with_items=False)
            for order in service.list_orders(
                db, customer_id=customer_id, status=status
            )
        ]
    )


@router.get(
    "/{order_id}",
    response_model=ApiResponse[OrderData],
)
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
):
    order = service.get_order(db, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order tidak ditemukan.")
    return ApiResponse(data=_order_data(db, order, with_items=True))


@router.post(
    "",
    response_model=ApiResponse[OrderCreateData],
    status_code=status.HTTP_201_CREATED,
)
def create_order(
    payload: OrderCreate,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(require_owner),
):
    try:
        order, replayed = service.create_order(
            db=db,
            owner=owner,
            customer_id=payload.customer_id,
            request_id=payload.request_id,
            items=[item.model_dump() for item in payload.items],
        )
    except OrderNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except OrderConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return ApiResponse(
        data=OrderCreateData(
            order=_order_data(db, order, with_items=True),
            replayed=replayed,
        )
    )


@router.post(
    "/{order_id}/submit",
    response_model=ApiResponse[OrderData],
)
def submit_order(
    order_id: int,
    payload: OrderTransitionRequest,
    request: Request,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(require_owner),
):
    require_fresh_owner_password(
        db=db,
        owner=owner,
        owner_password=payload.owner_password,
        request=request,
    )
    order = service.get_order(db, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order tidak ditemukan.")
    try:
        order, _ = service.submit_order(db=db, owner=owner, order=order)
    except OrderConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return ApiResponse(data=_order_data(db, order, with_items=True))


@router.post(
    "/{order_id}/cancel",
    response_model=ApiResponse[OrderData],
)
def cancel_order(
    order_id: int,
    payload: OrderTransitionRequest,
    request: Request,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(require_owner),
):
    require_fresh_owner_password(
        db=db,
        owner=owner,
        owner_password=payload.owner_password,
        request=request,
    )
    order = service.get_order(db, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order tidak ditemukan.")
    try:
        order, _ = service.cancel_order(db=db, owner=owner, order=order)
    except OrderConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return ApiResponse(data=_order_data(db, order, with_items=True))
