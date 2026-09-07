from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)
from sqlalchemy.orm import Session

from app.auth.rbac import require_owner
from app.db.session import get_db
from app.models import AdminUser
from app.schemas.common import ApiResponse
from app.schemas.payment_settings import (
    PaymentSettingsData,
    PaymentSettingsUpdateRequest,
)
from app.services.payment_settings_service import (
    PaymentSettingsNotFoundError,
    get_payment_settings,
    serialize_payment_settings,
    update_payment_settings,
)


router = APIRouter(
    prefix="/payment/settings",
    tags=["payment-settings"],
)


@router.get(
    "",
    response_model=ApiResponse[
        PaymentSettingsData
    ],
)
def read_payment_settings(
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    try:
        row = get_payment_settings(
            db
        )
    except PaymentSettingsNotFoundError:
        raise HTTPException(
            status_code=(
                status.HTTP_404_NOT_FOUND
            ),
            detail=(
                "Payment settings "
                "belum tersedia."
            ),
        )

    return ApiResponse(
        data=serialize_payment_settings(
            row
        )
    )


@router.put(
    "",
    response_model=ApiResponse[
        PaymentSettingsData
    ],
)
def replace_payment_settings(
    payload: PaymentSettingsUpdateRequest,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    try:
        row, changed_fields = (
            update_payment_settings(
                db=db,
                owner=owner,
                payload=payload,
            )
        )

    except PaymentSettingsNotFoundError:
        raise HTTPException(
            status_code=(
                status.HTTP_404_NOT_FOUND
            ),
            detail=(
                "Payment settings "
                "belum tersedia."
            ),
        )

    return ApiResponse(
        data=serialize_payment_settings(
            row
        ),
        meta={
            "changed_fields":
                changed_fields,
        },
    )
