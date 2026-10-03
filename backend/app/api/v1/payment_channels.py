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
from app.schemas.payment_channels import (
    PaymentChannelCreate,
    PaymentChannelData,
    PaymentChannelDeleteData,
    PaymentChannelDeleteRequest,
    PaymentChannelDeleteRequestPayload,
    PaymentChannelLifecycleData,
    PaymentChannelLifecycleUpdate,
    PaymentChannelLifecycleUpdateRequest,
    PaymentChannelUpdate,
    PaymentChannelUpdateRequest,
)
from app.services.payment_channels_service import (
    PaymentChannelConflictError,
    PaymentChannelHardDeleteDisabledError,
    PaymentChannelNotFoundError,
    channel_is_retired,
    create_payment_channel,
    delete_payment_channel,
    get_payment_channel,
    list_payment_channels,
    serialize_payment_channel,
    set_channel_retired,
    update_payment_channel,
)


router = APIRouter(
    prefix="/payment/channels",
    tags=["payment-channels"],
)


@router.get(
    "",
    response_model=ApiResponse[
        list[PaymentChannelData]
    ],
)
def read_payment_channels(
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    rows = list_payment_channels(
        db
    )

    return ApiResponse(
        data=[
            serialize_payment_channel(
                row
            )
            for row in rows
        ]
    )


@router.post(
    "",
    response_model=ApiResponse[
        PaymentChannelData
    ],
    status_code=(
        status.HTTP_201_CREATED
    ),
)
def create_channel(
    payload: PaymentChannelCreate,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    row = create_payment_channel(
        db=db,
        owner=owner,
        payload=payload,
    )

    return ApiResponse(
        data=serialize_payment_channel(
            row
        )
    )


@router.put(
    "/{channel_id}",
    response_model=ApiResponse[
        PaymentChannelData
    ],
)
def replace_channel(
    channel_id: int,
    payload: PaymentChannelUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    require_fresh_owner_password(
        db=db,
        owner=owner,
        owner_password=payload.owner_password,
        request=request,
    )
    try:
        row = get_payment_channel(
            db,
            channel_id,
        )

    except PaymentChannelNotFoundError:
        raise HTTPException(
            status_code=(
                status.HTTP_404_NOT_FOUND
            ),
            detail=(
                "Payment channel "
                "tidak ditemukan."
            ),
        )

    try:
        row, changed_fields = (
            update_payment_channel(
                db=db,
                owner=owner,
                channel=row,
                payload=service_payload(
                    payload,
                    PaymentChannelUpdate,
                ),
            )
        )
    except PaymentChannelConflictError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )

    return ApiResponse(
        data=serialize_payment_channel(
            row
        ),
        meta={
            "changed_fields":
                changed_fields,
        },
    )


@router.post(
    "/{channel_id}/lifecycle",
    response_model=ApiResponse[
        PaymentChannelLifecycleData
    ],
)
def change_channel_lifecycle(
    channel_id: int,
    payload: PaymentChannelLifecycleUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    require_fresh_owner_password(
        db=db,
        owner=owner,
        owner_password=payload.owner_password,
        request=request,
    )
    try:
        row = get_payment_channel(
            db,
            channel_id,
            for_update=True,
        )
    except PaymentChannelNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment channel tidak ditemukan.",
        )

    try:
        row, changed = set_channel_retired(
            db=db,
            owner=owner,
            channel=row,
            payload=service_payload(
                payload,
                PaymentChannelLifecycleUpdate,
            ),
        )
    except PaymentChannelConflictError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )

    return ApiResponse(
        data=PaymentChannelLifecycleData(
            id=row.id,
            retired=channel_is_retired(row),
            status=row.status.value,
            changed=changed,
        ),
        meta={"changed": changed},
    )


@router.delete(
    "/{channel_id}",
    response_model=ApiResponse[
        PaymentChannelDeleteData
    ],
)
def remove_channel(
    channel_id: int,
    payload: PaymentChannelDeleteRequestPayload,
    request: Request,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    require_fresh_owner_password(
        db=db,
        owner=owner,
        owner_password=payload.owner_password,
        request=request,
    )
    try:
        row = get_payment_channel(
            db,
            channel_id,
            for_update=True,
        )
    except PaymentChannelNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment channel tidak ditemukan.",
        )

    try:
        deleted_id = delete_payment_channel(
            db=db,
            owner=owner,
            channel=row,
            payload=service_payload(
                payload,
                PaymentChannelDeleteRequest,
            ),
        )
    except PaymentChannelHardDeleteDisabledError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )
    except PaymentChannelConflictError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )

    return ApiResponse(
        data=PaymentChannelDeleteData(
            deleted=True,
            id=deleted_id,
        )
    )
