from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response,
    status,
)
from sqlalchemy.orm import Session

from app.auth.rbac import require_owner
from app.db.session import get_db
from app.models import AdminUser
from app.schemas.broadcast_jobs import (
    BroadcastJobCancelRequest,
    BroadcastJobData,
    BroadcastJobDispatchRequest,
    BroadcastJobPlanRequest,
)
from app.schemas.common import ApiResponse
from app.services.broadcast_jobs_service import (
    BroadcastIdempotencyConflictError,
    BroadcastJobInvalidStateError,
    BroadcastJobNotFoundError,
    BroadcastPackageNotFoundError,
    BroadcastTemplateNotFoundError,
    cancel_broadcast_job,
    create_broadcast_job,
    dispatch_broadcast_job,
    get_broadcast_job,
    list_broadcast_jobs,
    serialize_broadcast_job,
)


router = APIRouter(
    prefix="/payment/broadcast/jobs",
    tags=["payment-broadcast-jobs"],
)


@router.get(
    "",
    response_model=ApiResponse[
        list[BroadcastJobData]
    ],
)
def read_broadcast_jobs(
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    rows = list_broadcast_jobs(
        db
    )

    return ApiResponse(
        data=[
            serialize_broadcast_job(
                row
            )
            for row in rows
        ]
    )


@router.post(
    "",
    response_model=ApiResponse[
        BroadcastJobData
    ],
    status_code=(
        status.HTTP_201_CREATED
    ),
    responses={
        200: {
            "description": (
                "Idempotent replay: job "
                "sudah ada dengan payload "
                "kompatibel."
            ),
        },
        409: {
            "description": (
                "Idempotency key dipakai "
                "ulang dengan payload "
                "berbeda."
            ),
        },
    },
)
def plan_broadcast_job(
    payload: BroadcastJobPlanRequest,
    response: Response,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    # PAY-022 write contract: audience dibatasi di schema
    # (`BroadcastPlanAudienceValue`), jadi `pending`/`package` ditolak
    # sebagai 422 sebelum sampai ke service. GET/list tetap memakai
    # `BroadcastAudienceValue` supaya historical job tetap terbaca.
    try:
        row, created = (
            create_broadcast_job(
                db=db,
                owner=owner,
                payload=payload,
            )
        )

    except BroadcastTemplateNotFoundError:
        raise HTTPException(
            status_code=404,
            detail=(
                "Broadcast template "
                "tidak ditemukan."
            ),
        )

    except BroadcastPackageNotFoundError:
        raise HTTPException(
            status_code=404,
            detail=(
                "VIP package "
                "tidak ditemukan."
            ),
        )

    except BroadcastIdempotencyConflictError:
        raise HTTPException(
            status_code=409,
            detail=(
                "Idempotency key sudah "
                "digunakan dengan payload "
                "berbeda. Gunakan key baru "
                "atau sesuaikan payload."
            ),
        )

    # Status HTTP harus benar-benar diterapkan
    # pada response, bukan hanya dihitung.
    response.status_code = (
        status.HTTP_201_CREATED
        if created
        else status.HTTP_200_OK
    )

    return ApiResponse(
        data=serialize_broadcast_job(
            row
        ),
        meta={
            "created": created,
            "telegram_api_called":
                False,
        },
    )


@router.post(
    "/{job_id}/cancel",
    response_model=ApiResponse[
        BroadcastJobData
    ],
)
def cancel_job(
    job_id: int,
    payload: BroadcastJobCancelRequest,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    try:
        row = get_broadcast_job(
            db,
            job_id,
        )

    except BroadcastJobNotFoundError:
        raise HTTPException(
            status_code=404,
            detail=(
                "Broadcast job "
                "tidak ditemukan."
            ),
        )

    try:
        row = cancel_broadcast_job(
            db=db,
            owner=owner,
            job=row,
            reason=payload.reason,
        )

    except BroadcastJobNotFoundError:
        raise HTTPException(
            status_code=404,
            detail=(
                "Broadcast job "
                "tidak ditemukan."
            ),
        )

    except BroadcastJobInvalidStateError:
        raise HTTPException(
            status_code=409,
            detail=(
                "Hanya broadcast job "
                "PLANNED yang dapat "
                "dibatalkan."
            ),
        )

    return ApiResponse(
        data=serialize_broadcast_job(
            row
        ),
        meta={
            "telegram_api_called":
                False,
        },
    )


@router.post(
    "/{job_id}/dispatch",
    response_model=ApiResponse[
        BroadcastJobData
    ],
)
def dispatch_job(
    job_id: int,
    payload: BroadcastJobDispatchRequest,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    try:
        row = get_broadcast_job(
            db,
            job_id,
        )

    except BroadcastJobNotFoundError:
        raise HTTPException(
            status_code=404,
            detail=(
                "Broadcast job "
                "tidak ditemukan."
            ),
        )

    try:
        row, dispatched = (
            dispatch_broadcast_job(
                db=db,
                owner=owner,
                job=row,
                reason=payload.reason,
            )
        )

    except BroadcastJobInvalidStateError:
        raise HTTPException(
            status_code=409,
            detail=(
                "Hanya broadcast job "
                "PLANNED yang dapat "
                "dikirim ke execution queue."
            ),
        )

    return ApiResponse(
        data=serialize_broadcast_job(
            row
        ),
        meta={
            "dispatched": dispatched,
            "telegram_api_called": False,
        },
    )
