from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.rbac import require_admin_or_owner, require_owner
from app.auth.reauth import require_fresh_owner_password, service_payload
from app.db.session import get_db
from app.models import AdminUser
from app.schemas.catalog_manage import (
    CatalogAssignmentCreate,
    CatalogAssignmentCreateRequest,
    CatalogAssignmentData,
    CatalogAssignmentUpdate,
    CatalogAssignmentUpdateRequest,
    CatalogCapabilityCreate,
    CatalogCapabilityCreateRequest,
    CatalogCapabilityManageData,
    CatalogCapabilityRef,
    CatalogCapabilityUpdate,
    CatalogCapabilityUpdateRequest,
    CatalogLifecycleData,
    CatalogLifecycleUpdate,
    CatalogLifecycleUpdateRequest,
    CatalogOfferCreate,
    CatalogOfferCreateRequest,
    CatalogOfferManageData,
    CatalogOfferUpdate,
    CatalogOfferUpdateRequest,
    CatalogPlanCreate,
    CatalogPlanCreateRequest,
    CatalogPlanManageData,
    CatalogPlanUpdate,
    CatalogPlanUpdateRequest,
    CatalogProductCreate,
    CatalogProductCreateRequest,
    CatalogProductManageData,
    CatalogProductUpdate,
    CatalogProductUpdateRequest,
)
from app.schemas.common import ApiResponse
from app.services import catalog_manage_service as service
from app.services.catalog_manage_service import (
    CatalogConflictError,
    CatalogNotFoundError,
)


router = APIRouter(
    prefix="/catalog/manage",
    tags=["catalog-management"],
)


def _offer_data(offer) -> CatalogOfferManageData:
    return CatalogOfferManageData(
        id=offer.id,
        slug=offer.slug,
        name=offer.name,
        offer_type=offer.offer_type,
        duration_days=offer.duration_days,
        price=offer.price,
        is_active=offer.is_active,
    )


def _plan_data(db: Session, plan) -> CatalogPlanManageData:
    assignments = service.plan_assignments(db, plan_id=plan.id)
    offers = service.list_offers(db, plan_id=plan.id)
    return CatalogPlanManageData(
        id=plan.id,
        product_id=plan.product_id,
        code=plan.code,
        slug=plan.slug,
        name=plan.name,
        description=plan.description,
        sort_order=plan.sort_order,
        is_active=plan.is_active,
        offers=[_offer_data(offer) for offer in offers],
        capabilities=[
            CatalogCapabilityRef(
                id=capability.id,
                key=capability.key,
                name=capability.name,
                category=capability.category,
                availability=capability.availability,
                is_customer_facing=capability.is_customer_facing,
                is_active=capability.is_active,
                enabled=enabled,
            )
            for capability, enabled in assignments
        ],
    )


def _product_data(db: Session, product, *, with_plans: bool) -> CatalogProductManageData:
    plans = (
        [
            _plan_data(db, plan)
            for plan in service.list_plans(db, product_id=product.id)
        ]
        if with_plans
        else []
    )
    return CatalogProductManageData(
        id=product.id,
        slug=product.slug,
        name=product.name,
        description=product.description,
        is_active=product.is_active,
        plans=plans,
    )


def _capability_data(capability) -> CatalogCapabilityManageData:
    return CatalogCapabilityManageData(
        id=capability.id,
        key=capability.key,
        name=capability.name,
        category=capability.category,
        description=capability.description,
        availability=capability.availability,
        is_customer_facing=capability.is_customer_facing,
        is_active=capability.is_active,
    )


def _not_found(exc: CatalogNotFoundError) -> HTTPException:
    return HTTPException(status_code=404, detail=str(exc))


def _conflict(exc: CatalogConflictError) -> HTTPException:
    return HTTPException(status_code=409, detail=str(exc))


# ── Product ──────────────────────────────────────────────────────────


@router.get(
    "/products",
    response_model=ApiResponse[list[CatalogProductManageData]],
)
def list_products(
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
):
    return ApiResponse(
        data=[
            _product_data(db, product, with_plans=False)
            for product in service.list_products(db)
        ]
    )


@router.get(
    "/products/{product_id}",
    response_model=ApiResponse[CatalogProductManageData],
)
def get_product(
    product_id: int,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
):
    try:
        product = service._get_product(db, product_id)
    except CatalogNotFoundError as exc:
        raise _not_found(exc)
    return ApiResponse(data=_product_data(db, product, with_plans=True))


@router.post(
    "/products",
    response_model=ApiResponse[CatalogProductManageData],
    status_code=status.HTTP_201_CREATED,
)
def create_product(
    payload: CatalogProductCreateRequest,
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
        product = service.create_product(
            db, owner=owner, payload=service_payload(payload, CatalogProductCreate)
        )
    except CatalogConflictError as exc:
        raise _conflict(exc)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail=f"Product slug '{payload.slug}' sudah digunakan.",
        )
    return ApiResponse(data=_product_data(db, product, with_plans=False))


@router.patch(
    "/products/{product_id}",
    response_model=ApiResponse[CatalogProductManageData],
)
def update_product(
    product_id: int,
    payload: CatalogProductUpdateRequest,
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
        product = service._get_product(db, product_id)
    except CatalogNotFoundError as exc:
        raise _not_found(exc)
    product = service.update_product(
        db,
        owner=owner,
        product=product,
        payload=service_payload(payload, CatalogProductUpdate),
    )
    return ApiResponse(data=_product_data(db, product, with_plans=False))


@router.post(
    "/products/{product_id}/lifecycle",
    response_model=ApiResponse[CatalogLifecycleData],
)
def change_product_lifecycle(
    product_id: int,
    payload: CatalogLifecycleUpdateRequest,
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
        product = service._get_product(db, product_id)
    except CatalogNotFoundError as exc:
        raise _not_found(exc)
    product, changed = service.set_product_active(
        db,
        owner=owner,
        product=product,
        payload=service_payload(payload, CatalogLifecycleUpdate),
    )
    return ApiResponse(
        data=CatalogLifecycleData(
            id=product.id, is_active=product.is_active, changed=changed
        )
    )


# ── Plan ─────────────────────────────────────────────────────────────


@router.get(
    "/products/{product_id}/plans",
    response_model=ApiResponse[list[CatalogPlanManageData]],
)
def list_plans(
    product_id: int,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
):
    try:
        plans = service.list_plans(db, product_id=product_id)
    except CatalogNotFoundError as exc:
        raise _not_found(exc)
    return ApiResponse(data=[_plan_data(db, plan) for plan in plans])


@router.post(
    "/plans",
    response_model=ApiResponse[CatalogPlanManageData],
    status_code=status.HTTP_201_CREATED,
)
def create_plan(
    payload: CatalogPlanCreateRequest,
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
        plan = service.create_plan(
            db, owner=owner, payload=service_payload(payload, CatalogPlanCreate)
        )
    except CatalogNotFoundError as exc:
        raise _not_found(exc)
    except CatalogConflictError as exc:
        raise _conflict(exc)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Plan code/slug sudah digunakan pada product ini.",
        )
    return ApiResponse(data=_plan_data(db, plan))


@router.patch(
    "/plans/{plan_id}",
    response_model=ApiResponse[CatalogPlanManageData],
)
def update_plan(
    plan_id: int,
    payload: CatalogPlanUpdateRequest,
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
        plan = service._get_plan(db, plan_id)
    except CatalogNotFoundError as exc:
        raise _not_found(exc)
    plan = service.update_plan(
        db, owner=owner, plan=plan, payload=service_payload(payload, CatalogPlanUpdate)
    )
    return ApiResponse(data=_plan_data(db, plan))


@router.post(
    "/plans/{plan_id}/lifecycle",
    response_model=ApiResponse[CatalogLifecycleData],
)
def change_plan_lifecycle(
    plan_id: int,
    payload: CatalogLifecycleUpdateRequest,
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
        plan = service._get_plan(db, plan_id)
    except CatalogNotFoundError as exc:
        raise _not_found(exc)
    plan, changed = service.set_plan_active(
        db,
        owner=owner,
        plan=plan,
        payload=service_payload(payload, CatalogLifecycleUpdate),
    )
    return ApiResponse(
        data=CatalogLifecycleData(
            id=plan.id, is_active=plan.is_active, changed=changed
        )
    )


# ── Capability ───────────────────────────────────────────────────────


@router.get(
    "/capabilities",
    response_model=ApiResponse[list[CatalogCapabilityManageData]],
)
def list_capabilities(
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
):
    return ApiResponse(
        data=[
            _capability_data(capability)
            for capability in service.list_capabilities(db)
        ]
    )


@router.post(
    "/capabilities",
    response_model=ApiResponse[CatalogCapabilityManageData],
    status_code=status.HTTP_201_CREATED,
)
def create_capability(
    payload: CatalogCapabilityCreateRequest,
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
        capability = service.create_capability(
            db, owner=owner, payload=service_payload(payload, CatalogCapabilityCreate)
        )
    except CatalogConflictError as exc:
        raise _conflict(exc)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail=f"Capability key '{payload.key}' sudah digunakan.",
        )
    return ApiResponse(data=_capability_data(capability))


@router.patch(
    "/capabilities/{capability_id}",
    response_model=ApiResponse[CatalogCapabilityManageData],
)
def update_capability(
    capability_id: int,
    payload: CatalogCapabilityUpdateRequest,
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
        capability = service._get_capability(db, capability_id)
    except CatalogNotFoundError as exc:
        raise _not_found(exc)
    capability = service.update_capability(
        db,
        owner=owner,
        capability=capability,
        payload=service_payload(payload, CatalogCapabilityUpdate),
    )
    return ApiResponse(data=_capability_data(capability))


@router.post(
    "/capabilities/{capability_id}/lifecycle",
    response_model=ApiResponse[CatalogLifecycleData],
)
def change_capability_lifecycle(
    capability_id: int,
    payload: CatalogLifecycleUpdateRequest,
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
        capability = service._get_capability(db, capability_id)
    except CatalogNotFoundError as exc:
        raise _not_found(exc)
    capability, changed = service.set_capability_active(
        db,
        owner=owner,
        capability=capability,
        payload=service_payload(payload, CatalogLifecycleUpdate),
    )
    return ApiResponse(
        data=CatalogLifecycleData(
            id=capability.id,
            is_active=capability.is_active,
            changed=changed,
        )
    )


@router.post(
    "/plans/{plan_id}/capabilities",
    response_model=ApiResponse[CatalogAssignmentData],
)
def assign_capability(
    plan_id: int,
    payload: CatalogAssignmentCreateRequest,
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
        assignment, changed = service.assign_capability(
            db,
            owner=owner,
            plan_id=plan_id,
            payload=service_payload(payload, CatalogAssignmentCreate),
        )
    except CatalogNotFoundError as exc:
        raise _not_found(exc)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Capability sudah di-assign ke plan ini.",
        )
    return ApiResponse(
        data=CatalogAssignmentData(
            assignment_id=assignment.id,
            plan_id=plan_id,
            capability_id=payload.capability_id,
            enabled=assignment.enabled,
            changed=changed,
        )
    )


@router.patch(
    "/plans/{plan_id}/capabilities/{capability_id}",
    response_model=ApiResponse[CatalogAssignmentData],
)
def change_assignment(
    plan_id: int,
    capability_id: int,
    payload: CatalogAssignmentUpdateRequest,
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
        assignment, changed = service.set_assignment_enabled(
            db,
            owner=owner,
            plan_id=plan_id,
            capability_id=capability_id,
            payload=service_payload(payload, CatalogAssignmentUpdate),
        )
    except CatalogNotFoundError as exc:
        raise _not_found(exc)
    return ApiResponse(
        data=CatalogAssignmentData(
            assignment_id=assignment.id,
            plan_id=plan_id,
            capability_id=capability_id,
            enabled=assignment.enabled,
            changed=changed,
        )
    )


# ── Offer ────────────────────────────────────────────────────────────


@router.get(
    "/plans/{plan_id}/offers",
    response_model=ApiResponse[list[CatalogOfferManageData]],
)
def list_offers(
    plan_id: int,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
):
    try:
        offers = service.list_offers(db, plan_id=plan_id)
    except CatalogNotFoundError as exc:
        raise _not_found(exc)
    return ApiResponse(data=[_offer_data(offer) for offer in offers])


@router.post(
    "/offers",
    response_model=ApiResponse[CatalogOfferManageData],
    status_code=status.HTTP_201_CREATED,
)
def create_offer(
    payload: CatalogOfferCreateRequest,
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
        offer = service.create_offer(
            db, owner=owner, payload=service_payload(payload, CatalogOfferCreate)
        )
    except CatalogNotFoundError as exc:
        raise _not_found(exc)
    except CatalogConflictError as exc:
        raise _conflict(exc)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail=f"Offer slug '{payload.slug}' sudah digunakan.",
        )
    return ApiResponse(data=_offer_data(offer))


@router.patch(
    "/offers/{offer_id}",
    response_model=ApiResponse[CatalogOfferManageData],
)
def update_offer(
    offer_id: int,
    payload: CatalogOfferUpdateRequest,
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
        offer = service._get_offer(db, offer_id)
    except CatalogNotFoundError as exc:
        raise _not_found(exc)
    offer = service.update_offer(
        db,
        owner=owner,
        offer=offer,
        payload=service_payload(payload, CatalogOfferUpdate),
    )
    return ApiResponse(data=_offer_data(offer))


@router.post(
    "/offers/{offer_id}/lifecycle",
    response_model=ApiResponse[CatalogLifecycleData],
)
def change_offer_lifecycle(
    offer_id: int,
    payload: CatalogLifecycleUpdateRequest,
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
        offer = service._get_offer(db, offer_id)
    except CatalogNotFoundError as exc:
        raise _not_found(exc)
    offer, changed = service.set_offer_active(
        db,
        owner=owner,
        offer=offer,
        payload=service_payload(payload, CatalogLifecycleUpdate),
    )
    return ApiResponse(
        data=CatalogLifecycleData(
            id=offer.id, is_active=offer.is_active, changed=changed
        )
    )
