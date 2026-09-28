from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth.rbac import require_admin_or_owner, require_owner
from app.db.session import get_db
from app.models import AdminUser, BotDefinition, BotDefinitionRelease, BotInstance, Customer, RentalEntitlement
from app.schemas.bot_instance import (
    BotInstanceCreate,
    BotInstanceData,
    BotInstanceLifecycleData,
    BotInstanceOwnership,
    BotInstanceRentalCreate,
    BotInstanceReleaseAssign,
    BotInstanceReleaseAssignmentData,
    BotInstanceReleaseHistoryData,
    BotInstanceReleaseState,
    BotInstanceUpdate,
)
from app.schemas.common import ApiResponse
from app.services import bot_instance_service as service
from app.services.rental_entitlement_service import effective_rental_status

router = APIRouter(prefix="/bot-instances", tags=["bot-instances"])


def _instance_data(db: Session, instance: BotInstance) -> BotInstanceData:
    definition = db.get(BotDefinition, instance.definition_id)
    release = db.get(BotDefinitionRelease, instance.release_id) if instance.release_id else None
    current_release = db.query(BotDefinitionRelease).filter(
        BotDefinitionRelease.definition_id == instance.definition_id,
        BotDefinitionRelease.is_current.is_(True),
    ).one_or_none()
    customer = db.get(Customer, instance.customer_id) if instance.customer_id else None
    entitlement = db.get(RentalEntitlement, instance.rental_entitlement_id) if instance.rental_entitlement_id else None
    rental_starts_at = None
    rental_expires_at = None
    rental_effective_status = None
    if entitlement:
        rental_starts_at = entitlement.starts_at
        rental_expires_at = entitlement.expires_at
        rental_effective_status = effective_rental_status(entitlement).value
    if release is None:
        release_state = BotInstanceReleaseState.UNASSIGNED
    elif not release.is_active:
        release_state = BotInstanceReleaseState.INACTIVE_SELECTED
    elif current_release is not None and release.id == current_release.id:
        release_state = BotInstanceReleaseState.CURRENT
    else:
        release_state = BotInstanceReleaseState.NON_CURRENT
    return BotInstanceData(
        id=instance.id,
        instance_key=instance.instance_key,
        definition_id=instance.definition_id,
        definition_key=definition.key if definition else "",
        release_id=instance.release_id,
        release_version=release.version if release else None,
        rental_entitlement_id=instance.rental_entitlement_id,
        rental_entitlement_reference=entitlement.entitlement_reference if entitlement else None,
        rental_entitlement_starts_at=rental_starts_at,
        rental_entitlement_expires_at=rental_expires_at,
        rental_entitlement_effective_status=rental_effective_status,
        selected_release_active=release.is_active if release else None,
        current_release_id=current_release.id if current_release else None,
        current_release_version=current_release.version if current_release else None,
        release_state=release_state,
        ownership=instance.ownership,
        customer_id=instance.customer_id,
        customer_telegram_user_id=customer.telegram_user_id if customer else None,
        customer_telegram_username=customer.telegram_username if customer else None,
        is_active=instance.is_active,
        created_at=instance.created_at,
        updated_at=instance.updated_at,
    )


def _raise_service_error(error: Exception) -> None:
    if isinstance(error, service.BotInstanceNotFoundError):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error))
    if isinstance(error, service.BotInstanceConflictError):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error))
    if isinstance(error, service.RentalEntitlementInstanceError):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(error))
    raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(error))


@router.get("", response_model=ApiResponse[list[BotInstanceData]])
def list_instances_route(
    ownership: BotInstanceOwnership | None = Query(default=None),
    customer_id: int | None = Query(default=None, gt=0),
    definition_id: int | None = Query(default=None, gt=0),
    is_active: bool | None = Query(default=None),
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
) -> ApiResponse[list[BotInstanceData]]:
    instances = service.list_instances(
        db,
        ownership=ownership.value if ownership else None,
        customer_id=customer_id,
        definition_id=definition_id,
        is_active=is_active,
    )
    return ApiResponse(data=[_instance_data(db, instance) for instance in instances])


@router.post("", response_model=ApiResponse[BotInstanceData], status_code=status.HTTP_201_CREATED)
def create_instance_route(
    payload: BotInstanceCreate,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_owner),
) -> ApiResponse[BotInstanceData]:
    try:
        instance = service.create_instance(db, owner=current_admin, payload=payload)
    except (
        service.BotInstanceNotFoundError,
        service.BotInstanceConflictError,
        service.BotInstanceValidationError,
    ) as error:
        db.rollback()
        _raise_service_error(error)
    return ApiResponse(data=_instance_data(db, instance))


@router.post("/rental", response_model=ApiResponse[BotInstanceData], status_code=status.HTTP_201_CREATED)
def create_rental_instance_route(
    payload: BotInstanceRentalCreate,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_owner),
) -> ApiResponse[BotInstanceData]:
    try:
        instance = service.ensure_instance_for_rental_entitlement(
            db,
            owner=current_admin,
            rental_entitlement_id=payload.rental_entitlement_id,
            definition_id=payload.definition_id,
            release_id=payload.release_id,
            instance_key=payload.instance_key,
        )
    except service.RentalEntitlementInstanceError as error:
        db.rollback()
        _raise_service_error(error)
    return ApiResponse(data=_instance_data(db, instance))


@router.get("/{instance_id}", response_model=ApiResponse[BotInstanceData])
def get_instance_route(
    instance_id: int,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
) -> ApiResponse[BotInstanceData]:
    try:
        instance = service.get_instance(db, instance_id)
    except service.BotInstanceNotFoundError as error:
        _raise_service_error(error)
    return ApiResponse(data=_instance_data(db, instance))


@router.post(
    "/{instance_id}/lifecycle",
    response_model=ApiResponse[BotInstanceLifecycleData],
)
def change_instance_lifecycle_route(
    instance_id: int,
    payload: BotInstanceUpdate,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_owner),
) -> ApiResponse[BotInstanceLifecycleData]:
    try:
        instance = service.get_instance(db, instance_id)
        instance, changed = service.update_instance(
            db, owner=current_admin, instance=instance, payload=payload
        )
    except service.BotInstanceNotFoundError as error:
        _raise_service_error(error)
    return ApiResponse(
        data=BotInstanceLifecycleData(
            id=instance.id,
            is_active=instance.is_active,
            changed=changed,
        )
    )


@router.post(
    "/{instance_id}/release",
    response_model=ApiResponse[BotInstanceReleaseAssignmentData],
)
def assign_instance_release_route(
    instance_id: int,
    payload: BotInstanceReleaseAssign,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_owner),
) -> ApiResponse[BotInstanceReleaseAssignmentData]:
    try:
        instance, release, changed = service.assign_release(
            db,
            owner=current_admin,
            instance_id=instance_id,
            release_id=payload.release_id,
        )
    except (
        service.BotInstanceNotFoundError,
        service.BotInstanceValidationError,
    ) as error:
        db.rollback()
        _raise_service_error(error)
    return ApiResponse(
        data=BotInstanceReleaseAssignmentData(
            id=instance.id,
            release_id=release.id,
            release_version=release.version,
            changed=changed,
        )
    )


@router.get(
    "/{instance_id}/release-history",
    response_model=ApiResponse[list[BotInstanceReleaseHistoryData]],
)
def list_instance_release_history_route(
    instance_id: int,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
) -> ApiResponse[list[BotInstanceReleaseHistoryData]]:
    try:
        history = service.list_release_history(db, instance_id=instance_id)
    except service.BotInstanceNotFoundError as error:
        _raise_service_error(error)

    release_ids = {
        release_id
        for row in history
        for release_id in (row.from_release_id, row.to_release_id)
        if release_id is not None
    }
    releases = {
        release.id: release
        for release in db.query(BotDefinitionRelease)
        .filter(BotDefinitionRelease.id.in_(release_ids))
        .all()
    } if release_ids else {}
    return ApiResponse(
        data=[
            BotInstanceReleaseHistoryData(
                id=row.id,
                bot_instance_id=row.bot_instance_id,
                definition_id=row.definition_id,
                from_release_id=row.from_release_id,
                from_release_version=(
                    releases[row.from_release_id].version
                    if row.from_release_id is not None
                    else None
                ),
                to_release_id=row.to_release_id,
                to_release_version=(
                    releases[row.to_release_id].version
                    if row.to_release_id is not None
                    else None
                ),
                changed_by_admin_id=row.changed_by_admin_id,
                created_at=row.created_at,
            )
            for row in history
        ]
    )