from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status,
)
from sqlalchemy.orm import Session

from app.auth.rbac import require_owner
from app.auth.reauth import (
    require_fresh_owner_password,
    service_payload,
)
from app.db.session import get_db
from app.models import AdminUser
from app.schemas.common import ApiResponse
from app.schemas.payment_promos import (
    PaymentPromoCreate,
    PaymentPromoData,
    PaymentPromoLifecycleUpdate,
    PaymentPromoLifecycleUpdateRequest,
    PaymentPromoUpdate,
    PaymentPromoUpdateRequest,
)
from app.services.payment_promo_management_service import (
    PaymentPromoConflictError,
    PaymentPromoNotFoundError,
    create_payment_promo,
    get_payment_promo,
    list_payment_promos,
    serialize_payment_promo,
    set_payment_promo_active,
    update_payment_promo,
)


router = APIRouter(
    prefix="/payment/promos",
    tags=["payment-promos"],
)


@router.get(
    "",
    response_model=ApiResponse[
        list[PaymentPromoData]
    ],
)
def read_payment_promos(
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(require_owner),
):
    del owner
    return ApiResponse(
        data=[
            serialize_payment_promo(promo)
            for promo in list_payment_promos(db)
        ]
    )


@router.get(
    "/{promo_code}",
    response_model=ApiResponse[PaymentPromoData],
)
def read_payment_promo(
    promo_code: str,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(require_owner),
):
    del owner
    try:
        promo = get_payment_promo(db, promo_code)
    except PaymentPromoNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Promo tidak ditemukan.",
        )
    return ApiResponse(
        data=serialize_payment_promo(promo)
    )


@router.post(
    "",
    response_model=ApiResponse[PaymentPromoData],
    status_code=status.HTTP_201_CREATED,
)
def add_payment_promo(
    payload: PaymentPromoCreate,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(require_owner),
):
    try:
        promo = create_payment_promo(
            db=db,
            owner=owner,
            payload=payload,
        )
    except PaymentPromoConflictError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Kode promo sudah digunakan.",
        )
    return ApiResponse(
        data=serialize_payment_promo(promo)
    )


@router.put(
    "/{promo_code}",
    response_model=ApiResponse[PaymentPromoData],
)
def replace_payment_promo(
    promo_code: str,
    payload: PaymentPromoUpdateRequest,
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
    try:
        promo = get_payment_promo(db, promo_code)
    except PaymentPromoNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Promo tidak ditemukan.",
        )

    promo, changed_fields = update_payment_promo(
        db=db,
        owner=owner,
        promo=promo,
        payload=service_payload(
            payload,
            PaymentPromoUpdate,
        ),
    )
    return ApiResponse(
        data=serialize_payment_promo(promo),
        meta={"changed_fields": changed_fields},
    )


@router.patch(
    "/{promo_code}/lifecycle",
    response_model=ApiResponse[PaymentPromoData],
)
def change_payment_promo_lifecycle(
    promo_code: str,
    payload: PaymentPromoLifecycleUpdateRequest,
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
    try:
        promo = get_payment_promo(db, promo_code)
    except PaymentPromoNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Promo tidak ditemukan.",
        )

    promo, changed = set_payment_promo_active(
        db=db,
        owner=owner,
        promo=promo,
        is_active=payload.is_active,
    )
    return ApiResponse(
        data=serialize_payment_promo(promo),
        meta={"changed": changed},
    )
