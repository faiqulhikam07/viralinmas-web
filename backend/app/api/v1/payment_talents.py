from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.rbac import require_owner
from app.db.session import get_db
from app.models import AdminUser
from app.schemas.common import ApiResponse
from app.schemas.payment_talent import (
    PaymentTalentCreateRequest,
    PaymentTalentData,
    PaymentTalentUpdateRequest,
)
from app.services.payment_talent_service import (
    PaymentTalentConflictError,
    PaymentTalentNotFoundError,
    create_payment_talent,
    delete_payment_talent,
    get_payment_talent,
    list_payment_talents,
    serialize_payment_talent,
    update_payment_talent,
)

router = APIRouter(prefix="/payment/talents", tags=["payment-talents"])


@router.get("", response_model=ApiResponse[list[PaymentTalentData]])
def read_payment_talents(
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(require_owner),
):
    del owner
    return ApiResponse(
        data=[serialize_payment_talent(row) for row in list_payment_talents(db)]
    )


@router.post(
    "",
    response_model=ApiResponse[PaymentTalentData],
    status_code=status.HTTP_201_CREATED,
)
def add_payment_talent(
    payload: PaymentTalentCreateRequest,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(require_owner),
):
    try:
        row = create_payment_talent(db=db, owner=owner, payload=payload)
    except PaymentTalentConflictError:
        raise HTTPException(status_code=409, detail="Telegram user ID talent sudah terdaftar.")
    return ApiResponse(data=serialize_payment_talent(row))


@router.put("/{talent_id}", response_model=ApiResponse[PaymentTalentData])
def replace_payment_talent(
    talent_id: int,
    payload: PaymentTalentUpdateRequest,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(require_owner),
):
    try:
        talent = get_payment_talent(db, talent_id)
    except PaymentTalentNotFoundError:
        raise HTTPException(status_code=404, detail="Talent tidak ditemukan.")

    row, changed_fields = update_payment_talent(
        db=db, owner=owner, talent=talent, payload=payload
    )
    return ApiResponse(data=serialize_payment_talent(row), meta={"changed_fields": changed_fields})


@router.delete("/{talent_id}", response_model=ApiResponse[dict])
def remove_payment_talent(
    talent_id: int,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(require_owner),
):
    try:
        talent = get_payment_talent(db, talent_id)
    except PaymentTalentNotFoundError:
        raise HTTPException(status_code=404, detail="Talent tidak ditemukan.")

    delete_payment_talent(db=db, owner=owner, talent=talent)
    return ApiResponse(data={"deleted": True, "id": talent_id})
