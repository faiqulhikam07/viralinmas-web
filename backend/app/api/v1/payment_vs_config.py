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
from app.schemas.payment_vs_config import (
    PaymentVsConfigData,
    PaymentVsConfigUpdateRequest,
)
from app.services.payment_vs_config_service import (
    PaymentVsConfigNotFoundError,
    get_payment_vs_config,
    list_payment_vs_configs,
    serialize_payment_vs_config,
    update_payment_vs_config,
)


router = APIRouter(
    prefix="/payment/vs-config",
    tags=["payment-vcs-config"],
)


@router.get(
    "",
    response_model=ApiResponse[
        list[PaymentVsConfigData]
    ],
)
def read_vs_configs(
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    rows = list_payment_vs_configs(
        db
    )

    return ApiResponse(
        data=[
            serialize_payment_vs_config(
                row
            )
            for row in rows
        ],
        meta={
            "telegram_api_called":
                False,
        },
    )


@router.get(
    "/{legacy_admin_id}",
    response_model=ApiResponse[
        PaymentVsConfigData
    ],
)
def read_vs_config(
    legacy_admin_id: int,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    try:
        row = get_payment_vs_config(
            db,
            legacy_admin_id,
        )

    except PaymentVsConfigNotFoundError:
        raise HTTPException(
            status_code=(
                status.HTTP_404_NOT_FOUND
            ),
            detail=(
                "Payment VCS config "
                "tidak ditemukan."
            ),
        )

    return ApiResponse(
        data=serialize_payment_vs_config(
            row
        ),
        meta={
            "telegram_api_called":
                False,
        },
    )


@router.put(
    "/{legacy_admin_id}",
    response_model=ApiResponse[
        PaymentVsConfigData
    ],
)
def replace_vs_config(
    legacy_admin_id: int,
    payload: PaymentVsConfigUpdateRequest,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    try:
        row = get_payment_vs_config(
            db,
            legacy_admin_id,
        )

    except PaymentVsConfigNotFoundError:
        raise HTTPException(
            status_code=(
                status.HTTP_404_NOT_FOUND
            ),
            detail=(
                "Payment VCS config "
                "tidak ditemukan."
            ),
        )

    row, changed_fields = (
        update_payment_vs_config(
            db=db,
            owner=owner,
            config=row,
            payload=payload,
        )
    )

    return ApiResponse(
        data=serialize_payment_vs_config(
            row
        ),
        meta={
            "changed_fields":
                changed_fields,
            "telegram_api_called":
                False,
        },
    )
