from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth.rbac import require_admin_or_owner, require_owner
from app.db.session import get_db
from app.models import (
    AdminUser,
    BotDefinition,
    BotProvisioningJob,
    BotProvisioningJobState,
    RentalEntitlement,
)
from app.schemas.bot_provisioning import (
    BotProvisioningJobCancelData,
    BotProvisioningJobCreate,
    BotProvisioningJobData,
)
from app.schemas.common import ApiResponse
from app.services import bot_provisioning_service as service


router = APIRouter(prefix="/bot-provisioning-jobs", tags=["bot-provisioning-jobs"])


def _job_data(db: Session, job: BotProvisioningJob, *, reused: bool = False) -> BotProvisioningJobData:
    entitlement = db.get(RentalEntitlement, job.rental_entitlement_id)
    definition = db.get(BotDefinition, job.bot_definition_id)
    return BotProvisioningJobData(
        job_reference=job.job_reference,
        rental_entitlement_id=job.rental_entitlement_id,
        entitlement_reference=entitlement.entitlement_reference if entitlement else "",
        customer_id=job.customer_id,
        product_id=job.product_id,
        plan_id=job.plan_id,
        offer_id=job.offer_id,
        bot_definition_id=job.bot_definition_id,
        definition_key=definition.key if definition else "",
        selected_release_id=job.selected_release_id,
        selected_release_version=job.selected_release_version,
        bot_instance_id=job.bot_instance_id,
        state=job.state,
        attempt_count=job.attempt_count,
        last_error_code=service.sanitize_error_code(job.last_error_code),
        requested_by_admin_id=job.requested_by_admin_id,
        created_at=job.created_at,
        updated_at=job.updated_at,
        reused=reused,
    )


def _raise_service_error(error: Exception) -> None:
    if isinstance(error, service.BotProvisioningNotFoundError):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error))
    if isinstance(error, service.BotProvisioningConflictError):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error))
    raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(error))


@router.get("", response_model=ApiResponse[list[BotProvisioningJobData]])
def list_jobs_route(
    state: BotProvisioningJobState | None = Query(default=None),
    rental_entitlement_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
) -> ApiResponse[list[BotProvisioningJobData]]:
    jobs = service.list_jobs(
        db, state=state, rental_entitlement_id=rental_entitlement_id
    )
    return ApiResponse(data=[_job_data(db, job) for job in jobs])


@router.get("/{job_reference}", response_model=ApiResponse[BotProvisioningJobData])
def get_job_route(
    job_reference: str,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
) -> ApiResponse[BotProvisioningJobData]:
    try:
        job = service.get_job_by_reference(db, job_reference)
    except service.BotProvisioningNotFoundError as error:
        _raise_service_error(error)
    return ApiResponse(data=_job_data(db, job))


@router.post("", response_model=ApiResponse[BotProvisioningJobData], status_code=status.HTTP_201_CREATED)
def enqueue_job_route(
    payload: BotProvisioningJobCreate,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_owner),
) -> ApiResponse[BotProvisioningJobData]:
    try:
        job, reused = service.enqueue_provisioning_job(db, owner=current_admin, payload=payload)
    except (
        service.BotProvisioningNotFoundError,
        service.BotProvisioningConflictError,
        service.BotProvisioningValidationError,
    ) as error:
        db.rollback()
        _raise_service_error(error)
    response_status = status.HTTP_200_OK if reused else status.HTTP_201_CREATED
    return ApiResponse(data=_job_data(db, job, reused=reused))


@router.post(
    "/{job_reference}/cancel",
    response_model=ApiResponse[BotProvisioningJobCancelData],
)
def cancel_job_route(
    job_reference: str,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_owner),
) -> ApiResponse[BotProvisioningJobCancelData]:
    try:
        job = service.get_job_by_reference(db, job_reference)
        job, changed = service.cancel_pending_job(db, owner=current_admin, job=job)
    except (
        service.BotProvisioningNotFoundError,
        service.BotProvisioningValidationError,
    ) as error:
        db.rollback()
        _raise_service_error(error)
    return ApiResponse(
        data=BotProvisioningJobCancelData(
            job_reference=job.job_reference,
            state=job.state,
            changed=changed,
        )
    )
