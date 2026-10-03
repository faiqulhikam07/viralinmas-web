from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.rbac import require_admin_or_owner, require_owner
from app.auth.reauth import require_fresh_owner_password, service_payload
from app.db.session import get_db
from app.models import AdminUser, BotDefinition, BotDefinitionRelease
from app.schemas.bot_definition import (
    BotDefinitionCreate,
    BotDefinitionCreateRequest,
    BotDefinitionData,
    BotDefinitionUpdate,
    BotDefinitionUpdateRequest,
    BotReleaseCreate,
    BotReleaseCreateRequest,
    BotReleaseData,
    BotReleaseUpdate,
    BotReleaseUpdateRequest,
)
from app.schemas.common import ApiResponse
from app.services.bot_definition_service import (
    BotDefinitionConflictError,
    BotDefinitionNotFoundError,
    create_definition,
    create_release,
    get_current_release,
    get_definition,
    get_release,
    list_definitions,
    list_releases,
    update_definition,
    update_release,
)
from app.models import AuditLog


router = APIRouter(
    prefix="/bot-definitions",
    tags=["bot-definitions"],
)


def _release_data(rel: BotDefinitionRelease) -> BotReleaseData:
    return BotReleaseData(
        id=rel.id,
        definition_id=rel.definition_id,
        version=rel.version,
        runtime_metadata=dict(rel.runtime_metadata),
        is_current=rel.is_current,
        is_active=rel.is_active,
        created_at=rel.created_at,
        updated_at=rel.updated_at,
    )


def _def_data(db: Session, defn: BotDefinition) -> BotDefinitionData:
    current = get_current_release(db, definition_id=defn.id)
    from app.models import Product

    product_obj = db.get(Product, defn.product_id)
    return BotDefinitionData(
        id=defn.id,
        key=defn.key,
        product_id=defn.product_id,
        product_slug=product_obj.slug if product_obj else "",
        product_name=product_obj.name if product_obj else "",
        is_active=defn.is_active,
        current_release=_release_data(current) if current else None,
        created_at=defn.created_at,
        updated_at=defn.updated_at,
    )


@router.get("", response_model=ApiResponse[list[BotDefinitionData]])
def list_definitions_route(
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
) -> ApiResponse[list[BotDefinitionData]]:
    defs = list_definitions(db)
    return ApiResponse(data=[_def_data(db, d) for d in defs])


@router.post(
    "",
    response_model=ApiResponse[BotDefinitionData],
    status_code=status.HTTP_201_CREATED,
)
def create_definition_route(
    payload: BotDefinitionCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_owner),
) -> ApiResponse[BotDefinitionData]:
    require_fresh_owner_password(
        db=db,
        owner=current_admin,
        owner_password=payload.owner_password,
        request=request,
    )
    try:
        definition = create_definition(
            db, owner=current_admin, payload=service_payload(payload, BotDefinitionCreate)
        )
    except BotDefinitionConflictError as e:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))

    db.add(
        AuditLog(
            admin_user_id=current_admin.id,
            action="rental.bot_definition.create",
            resource_type="bot_definition",
            resource_id=str(definition.id),
            description=f"BotDefinition dibuat: {definition.key}",
        )
    )
    db.commit()

    return ApiResponse(data=_def_data(db, definition))


@router.get("/{definition_id}", response_model=ApiResponse[BotDefinitionData])
def get_definition_route(
    definition_id: int,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
) -> ApiResponse[BotDefinitionData]:
    definition = get_definition(db, definition_id)
    return ApiResponse(data=_def_data(db, definition))


@router.patch("/{definition_id}", response_model=ApiResponse[BotDefinitionData])
def update_definition_route(
    definition_id: int,
    payload: BotDefinitionUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_owner),
) -> ApiResponse[BotDefinitionData]:
    require_fresh_owner_password(
        db=db,
        owner=current_admin,
        owner_password=payload.owner_password,
        request=request,
    )
    definition = get_definition(db, definition_id)
    definition, _ = update_definition(
        db,
        owner=current_admin,
        definition=definition,
        payload=service_payload(payload, BotDefinitionUpdate),
    )

    db.add(
        AuditLog(
            admin_user_id=current_admin.id,
            action="rental.bot_definition.update",
            resource_type="bot_definition",
            resource_id=str(definition.id),
            description=f"BotDefinition diperbarui: {definition.key}",
        )
    )
    db.commit()

    return ApiResponse(data=_def_data(db, definition))


@router.get(
    "/{definition_id}/releases", response_model=ApiResponse[list[BotReleaseData]]
)
def list_releases_route(
    definition_id: int,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
) -> ApiResponse[list[BotReleaseData]]:
    releases = list_releases(db, definition_id=definition_id)
    return ApiResponse(data=[_release_data(r) for r in releases])


@router.post(
    "/{definition_id}/releases",
    response_model=ApiResponse[BotReleaseData],
    status_code=status.HTTP_201_CREATED,
)
def create_release_route(
    definition_id: int,
    payload: BotReleaseCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_owner),
) -> ApiResponse[BotReleaseData]:
    require_fresh_owner_password(
        db=db,
        owner=current_admin,
        owner_password=payload.owner_password,
        request=request,
    )
    definition = get_definition(db, definition_id)
    try:
        release = create_release(
            db,
            owner=current_admin,
            definition=definition,
            payload=service_payload(payload, BotReleaseCreate),
        )
    except BotDefinitionConflictError as e:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))

    db.add(
        AuditLog(
            admin_user_id=current_admin.id,
            action="rental.bot_release.create",
            resource_type="bot_definition_release",
            resource_id=str(release.id),
            description=f"BotDefinition release dibuat: {definition.key}@{release.version}",
        )
    )
    db.commit()

    return ApiResponse(data=_release_data(release))


@router.get(
    "/{definition_id}/releases/{release_id}", response_model=ApiResponse[BotReleaseData]
)
def get_release_route(
    definition_id: int,
    release_id: int,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
) -> ApiResponse[BotReleaseData]:
    release = get_release(db, release_id)
    if release.definition_id != definition_id:
        raise HTTPException(status_code=404, detail="Release tidak ditemukan.")
    return ApiResponse(data=_release_data(release))


@router.patch(
    "/{definition_id}/releases/{release_id}", response_model=ApiResponse[BotReleaseData]
)
def update_release_route(
    definition_id: int,
    release_id: int,
    payload: BotReleaseUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_owner),
) -> ApiResponse[BotReleaseData]:
    require_fresh_owner_password(
        db=db,
        owner=current_admin,
        owner_password=payload.owner_password,
        request=request,
    )
    release = get_release(db, release_id)
    if release.definition_id != definition_id:
        raise HTTPException(status_code=404, detail="Release tidak ditemukan.")
    release, _ = update_release(
        db,
        owner=current_admin,
        release=release,
        payload=service_payload(payload, BotReleaseUpdate),
    )

    db.add(
        AuditLog(
            admin_user_id=current_admin.id,
            action="rental.bot_release.update",
            resource_type="bot_definition_release",
            resource_id=str(release.id),
            description=f"BotDefinition release diperbarui: {release.version}",
        )
    )
    db.commit()

    return ApiResponse(data=_release_data(release))