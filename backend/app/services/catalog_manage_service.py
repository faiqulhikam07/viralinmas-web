from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AdminUser,
    AuditLog,
    Capability,
    PlanCapability,
    Product,
    ProductOffer,
    ProductPlan,
)
from app.schemas.catalog_manage import (
    CatalogAssignmentCreate,
    CatalogAssignmentUpdate,
    CatalogCapabilityCreate,
    CatalogCapabilityUpdate,
    CatalogLifecycleUpdate,
    CatalogOfferCreate,
    CatalogOfferUpdate,
    CatalogPlanCreate,
    CatalogPlanUpdate,
    CatalogProductCreate,
    CatalogProductUpdate,
)


class CatalogNotFoundError(Exception):
    pass


class CatalogConflictError(Exception):
    pass


def _audit(
    db: Session,
    *,
    owner: AdminUser,
    action: str,
    resource_type: str,
    resource_id: int,
    description: str,
    details: dict,
) -> None:
    db.add(
        AuditLog(
            admin_user_id=owner.id,
            action=action,
            resource_type=resource_type,
            resource_id=str(resource_id),
            description=description,
            details=details,
        )
    )


def _get_product(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None:
        raise CatalogNotFoundError("Product tidak ditemukan.")
    return product


def _get_plan(db: Session, plan_id: int) -> ProductPlan:
    plan = db.get(ProductPlan, plan_id)
    if plan is None:
        raise CatalogNotFoundError("Plan tidak ditemukan.")
    return plan


def _get_capability(db: Session, capability_id: int) -> Capability:
    capability = db.get(Capability, capability_id)
    if capability is None:
        raise CatalogNotFoundError("Capability tidak ditemukan.")
    return capability


def _get_offer(db: Session, offer_id: int) -> ProductOffer:
    offer = db.get(ProductOffer, offer_id)
    if offer is None:
        raise CatalogNotFoundError("Offer tidak ditemukan.")
    return offer


# ── Product ──────────────────────────────────────────────────────────


def list_products(db: Session) -> list[Product]:
    return list(
        db.scalars(select(Product).order_by(Product.id)).all()
    )


def create_product(
    db: Session,
    *,
    owner: AdminUser,
    payload: CatalogProductCreate,
) -> Product:
    existing = db.scalar(
        select(Product).where(Product.slug == payload.slug)
    )
    if existing is not None:
        raise CatalogConflictError(
            f"Product slug '{payload.slug}' sudah digunakan."
        )

    product = Product(
        slug=payload.slug,
        name=payload.name,
        description=payload.description,
    )
    db.add(product)
    db.flush()

    _audit(
        db,
        owner=owner,
        action="catalog.product.create",
        resource_type="product",
        resource_id=product.id,
        description=f"Product dibuat: {product.name}",
        details={"product_id": product.id, "slug": product.slug},
    )

    db.commit()
    db.refresh(product)
    return product


def update_product(
    db: Session,
    *,
    owner: AdminUser,
    product: Product,
    payload: CatalogProductUpdate,
) -> Product:
    changed: dict = {}
    if payload.name is not None and payload.name != product.name:
        changed["name"] = {"from": product.name, "to": payload.name}
        product.name = payload.name
    if payload.description != product.description and (
        payload.description is not None or "description" in payload.model_fields_set
    ):
        changed["description"] = {
            "from": product.description,
            "to": payload.description,
        }
        product.description = payload.description

    if changed:
        _audit(
            db,
            owner=owner,
            action="catalog.product.update",
            resource_type="product",
            resource_id=product.id,
            description=f"Product diperbarui: {product.name}",
            details={"product_id": product.id, "changed": changed},
        )

    db.commit()
    db.refresh(product)
    return product


def set_product_active(
    db: Session,
    *,
    owner: AdminUser,
    product: Product,
    payload: CatalogLifecycleUpdate,
) -> tuple[Product, bool]:
    changed = product.is_active != payload.is_active
    if changed:
        product.is_active = payload.is_active
        _audit(
            db,
            owner=owner,
            action=(
                "catalog.product.activate"
                if payload.is_active
                else "catalog.product.deactivate"
            ),
            resource_type="product",
            resource_id=product.id,
            description=(
                f"Product {'diaktifkan' if payload.is_active else 'dinonaktifkan'}: "
                f"{product.name}"
            ),
            details={"product_id": product.id, "is_active": payload.is_active},
        )

    db.commit()
    db.refresh(product)
    return product, changed


# ── Plan ─────────────────────────────────────────────────────────────


def list_plans(db: Session, *, product_id: int) -> list[ProductPlan]:
    _get_product(db, product_id)
    return list(
        db.scalars(
            select(ProductPlan)
            .where(ProductPlan.product_id == product_id)
            .order_by(ProductPlan.sort_order, ProductPlan.id)
        ).all()
    )


def create_plan(
    db: Session,
    *,
    owner: AdminUser,
    payload: CatalogPlanCreate,
) -> ProductPlan:
    product = db.scalar(
        select(Product).where(Product.id == payload.product_id)
    )
    if product is None:
        raise CatalogNotFoundError("Product tidak ditemukan.")

    code_conflict = db.scalar(
        select(ProductPlan).where(
            ProductPlan.product_id == payload.product_id,
            ProductPlan.code == payload.code,
        )
    )
    if code_conflict is not None:
        raise CatalogConflictError(
            f"Plan code '{payload.code}' sudah digunakan pada product ini."
        )

    slug_conflict = db.scalar(
        select(ProductPlan).where(
            ProductPlan.product_id == payload.product_id,
            ProductPlan.slug == payload.slug,
        )
    )
    if slug_conflict is not None:
        raise CatalogConflictError(
            f"Plan slug '{payload.slug}' sudah digunakan pada product ini."
        )

    plan = ProductPlan(
        product_id=payload.product_id,
        code=payload.code,
        slug=payload.slug,
        name=payload.name,
        description=payload.description,
        sort_order=payload.sort_order,
    )
    db.add(plan)
    db.flush()

    _audit(
        db,
        owner=owner,
        action="catalog.plan.create",
        resource_type="product_plan",
        resource_id=plan.id,
        description=f"Plan dibuat: {plan.code} ({product.name})",
        details={
            "plan_id": plan.id,
            "product_id": product.id,
            "code": plan.code,
        },
    )

    db.commit()
    db.refresh(plan)
    return plan


def update_plan(
    db: Session,
    *,
    owner: AdminUser,
    plan: ProductPlan,
    payload: CatalogPlanUpdate,
) -> ProductPlan:
    changed: dict = {}
    if payload.name is not None and payload.name != plan.name:
        changed["name"] = {"from": plan.name, "to": payload.name}
        plan.name = payload.name
    if "description" in payload.model_fields_set and (
        payload.description != plan.description
    ):
        changed["description"] = {
            "from": plan.description,
            "to": payload.description,
        }
        plan.description = payload.description
    if payload.sort_order is not None and payload.sort_order != plan.sort_order:
        changed["sort_order"] = {
            "from": plan.sort_order,
            "to": payload.sort_order,
        }
        plan.sort_order = payload.sort_order

    if changed:
        _audit(
            db,
            owner=owner,
            action="catalog.plan.update",
            resource_type="product_plan",
            resource_id=plan.id,
            description=f"Plan diperbarui: {plan.code}",
            details={"plan_id": plan.id, "changed": changed},
        )

    db.commit()
    db.refresh(plan)
    return plan


def set_plan_active(
    db: Session,
    *,
    owner: AdminUser,
    plan: ProductPlan,
    payload: CatalogLifecycleUpdate,
) -> tuple[ProductPlan, bool]:
    changed = plan.is_active != payload.is_active
    if changed:
        plan.is_active = payload.is_active
        _audit(
            db,
            owner=owner,
            action=(
                "catalog.plan.activate"
                if payload.is_active
                else "catalog.plan.deactivate"
            ),
            resource_type="product_plan",
            resource_id=plan.id,
            description=(
                f"Plan {'diaktifkan' if payload.is_active else 'dinonaktifkan'}: "
                f"{plan.code}"
            ),
            details={"plan_id": plan.id, "is_active": payload.is_active},
        )

    db.commit()
    db.refresh(plan)
    return plan, changed


# ── Capability ───────────────────────────────────────────────────────


def list_capabilities(db: Session) -> list[Capability]:
    return list(
        db.scalars(
            select(Capability).order_by(Capability.category, Capability.name)
        ).all()
    )


def create_capability(
    db: Session,
    *,
    owner: AdminUser,
    payload: CatalogCapabilityCreate,
) -> Capability:
    existing = db.scalar(
        select(Capability).where(Capability.key == payload.key)
    )
    if existing is not None:
        raise CatalogConflictError(
            f"Capability key '{payload.key}' sudah digunakan."
        )

    capability = Capability(
        key=payload.key,
        name=payload.name,
        category=payload.category,
        description=payload.description,
        availability=payload.availability,
        is_customer_facing=payload.is_customer_facing,
    )
    db.add(capability)
    db.flush()

    _audit(
        db,
        owner=owner,
        action="catalog.capability.create",
        resource_type="capability",
        resource_id=capability.id,
        description=f"Capability dibuat: {capability.key}",
        details={"capability_id": capability.id, "key": capability.key},
    )

    db.commit()
    db.refresh(capability)
    return capability


def update_capability(
    db: Session,
    *,
    owner: AdminUser,
    capability: Capability,
    payload: CatalogCapabilityUpdate,
) -> Capability:
    changed: dict = {}
    for field in (
        "name",
        "category",
        "description",
        "availability",
        "is_customer_facing",
    ):
        value = getattr(payload, field)
        if field in payload.model_fields_set and value != getattr(
            capability, field
        ):
            changed[field] = {"from": getattr(capability, field), "to": value}
            setattr(capability, field, value)

    if changed:
        _audit(
            db,
            owner=owner,
            action="catalog.capability.update",
            resource_type="capability",
            resource_id=capability.id,
            description=f"Capability diperbarui: {capability.key}",
            details={
                "capability_id": capability.id,
                "changed": {
                    key: {"from": str(item["from"]), "to": str(item["to"])}
                    for key, item in changed.items()
                },
            },
        )

    db.commit()
    db.refresh(capability)
    return capability


def set_capability_active(
    db: Session,
    *,
    owner: AdminUser,
    capability: Capability,
    payload: CatalogLifecycleUpdate,
) -> tuple[Capability, bool]:
    changed = capability.is_active != payload.is_active
    if changed:
        capability.is_active = payload.is_active
        _audit(
            db,
            owner=owner,
            action=(
                "catalog.capability.activate"
                if payload.is_active
                else "catalog.capability.deactivate"
            ),
            resource_type="capability",
            resource_id=capability.id,
            description=(
                f"Capability {'diaktifkan' if payload.is_active else 'dinonaktifkan'}: "
                f"{capability.key}"
            ),
            details={
                "capability_id": capability.id,
                "is_active": payload.is_active,
            },
        )

    db.commit()
    db.refresh(capability)
    return capability, changed


def assign_capability(
    db: Session,
    *,
    owner: AdminUser,
    plan_id: int,
    payload: CatalogAssignmentCreate,
) -> tuple[PlanCapability, bool]:
    plan = db.scalar(select(ProductPlan).where(ProductPlan.id == plan_id))
    if plan is None:
        raise CatalogNotFoundError("Plan tidak ditemukan.")
    capability = db.scalar(
        select(Capability).where(Capability.id == payload.capability_id)
    )
    if capability is None:
        raise CatalogNotFoundError("Capability tidak ditemukan.")

    existing = db.scalar(
        select(PlanCapability).where(
            PlanCapability.plan_id == plan_id,
            PlanCapability.capability_id == payload.capability_id,
        )
    )
    if existing is not None:
        if existing.enabled == payload.enabled:
            return existing, False
        existing.enabled = payload.enabled
        _audit(
            db,
            owner=owner,
            action=(
                "catalog.plan_capability.enable"
                if payload.enabled
                else "catalog.plan_capability.disable"
            ),
            resource_type="plan_capability",
            resource_id=existing.id,
            description=(
                f"Assignment capability {'diaktifkan' if payload.enabled else 'dinonaktifkan'}: "
                f"{capability.key} pada plan {plan.code}"
            ),
            details={
                "plan_id": plan_id,
                "capability_id": payload.capability_id,
                "enabled": payload.enabled,
            },
        )
        db.commit()
        db.refresh(existing)
        return existing, True

    assignment = PlanCapability(
        plan_id=plan_id,
        capability_id=payload.capability_id,
        enabled=payload.enabled,
    )
    db.add(assignment)
    db.flush()

    _audit(
        db,
        owner=owner,
        action="catalog.plan_capability.assign",
        resource_type="plan_capability",
        resource_id=assignment.id,
        description=(
            f"Capability di-assign: {capability.key} ke plan {plan.code}"
        ),
        details={
            "plan_id": plan_id,
            "capability_id": payload.capability_id,
            "enabled": payload.enabled,
        },
    )

    db.commit()
    db.refresh(assignment)
    return assignment, True


def set_assignment_enabled(
    db: Session,
    *,
    owner: AdminUser,
    plan_id: int,
    capability_id: int,
    payload: CatalogAssignmentUpdate,
) -> tuple[PlanCapability, bool]:
    assignment = db.scalar(
        select(PlanCapability).where(
            PlanCapability.plan_id == plan_id,
            PlanCapability.capability_id == capability_id,
        )
    )
    if assignment is None:
        raise CatalogNotFoundError("Assignment capability tidak ditemukan.")

    if assignment.enabled == payload.enabled:
        return assignment, False

    assignment.enabled = payload.enabled
    plan = db.get(ProductPlan, plan_id)
    capability = db.get(Capability, capability_id)
    _audit(
        db,
        owner=owner,
        action=(
            "catalog.plan_capability.enable"
            if payload.enabled
            else "catalog.plan_capability.disable"
        ),
        resource_type="plan_capability",
        resource_id=assignment.id,
        description=(
            f"Assignment capability {'diaktifkan' if payload.enabled else 'dinonaktifkan'}: "
            f"{capability.key if capability else capability_id} "
            f"pada plan {plan.code if plan else plan_id}"
        ),
        details={
            "plan_id": plan_id,
            "capability_id": capability_id,
            "enabled": payload.enabled,
        },
    )

    db.commit()
    db.refresh(assignment)
    return assignment, True


def plan_assignments(
    db: Session, *, plan_id: int
) -> list[tuple[Capability, bool]]:
    _get_plan(db, plan_id)
    rows = db.execute(
        select(Capability, PlanCapability.enabled)
        .join(
            PlanCapability,
            PlanCapability.capability_id == Capability.id,
        )
        .where(PlanCapability.plan_id == plan_id)
        .order_by(Capability.category, Capability.name)
    ).all()
    return [(row[0], bool(row[1])) for row in rows]


# ── Offer ────────────────────────────────────────────────────────────


def list_offers(db: Session, *, plan_id: int) -> list[ProductOffer]:
    _get_plan(db, plan_id)
    return list(
        db.scalars(
            select(ProductOffer)
            .where(ProductOffer.plan_id == plan_id)
            .order_by(ProductOffer.id)
        ).all()
    )


def create_offer(
    db: Session,
    *,
    owner: AdminUser,
    payload: CatalogOfferCreate,
) -> ProductOffer:
    plan = db.scalar(
        select(ProductPlan).where(ProductPlan.id == payload.plan_id)
    )
    if plan is None:
        raise CatalogNotFoundError("Plan tidak ditemukan.")

    existing = db.scalar(
        select(ProductOffer).where(ProductOffer.slug == payload.slug)
    )
    if existing is not None:
        raise CatalogConflictError(
            f"Offer slug '{payload.slug}' sudah digunakan."
        )

    offer = ProductOffer(
        plan_id=payload.plan_id,
        slug=payload.slug,
        name=payload.name,
        offer_type=payload.offer_type,
        duration_days=payload.duration_days,
    )
    db.add(offer)
    db.flush()

    _audit(
        db,
        owner=owner,
        action="catalog.offer.create",
        resource_type="product_offer",
        resource_id=offer.id,
        description=f"Offer dibuat: {offer.slug} (plan {plan.code})",
        details={
            "offer_id": offer.id,
            "plan_id": plan.id,
            "slug": offer.slug,
        },
    )

    db.commit()
    db.refresh(offer)
    return offer


def update_offer(
    db: Session,
    *,
    owner: AdminUser,
    offer: ProductOffer,
    payload: CatalogOfferUpdate,
) -> ProductOffer:
    changed: dict = {}
    if payload.name is not None and payload.name != offer.name:
        changed["name"] = {"from": offer.name, "to": payload.name}
        offer.name = payload.name
    if "duration_days" in payload.model_fields_set and (
        payload.duration_days != offer.duration_days
    ):
        changed["duration_days"] = {
            "from": offer.duration_days,
            "to": payload.duration_days,
        }
        offer.duration_days = payload.duration_days

    if changed:
        _audit(
            db,
            owner=owner,
            action="catalog.offer.update",
            resource_type="product_offer",
            resource_id=offer.id,
            description=f"Offer diperbarui: {offer.slug}",
            details={"offer_id": offer.id, "changed": changed},
        )

    db.commit()
    db.refresh(offer)
    return offer


def set_offer_active(
    db: Session,
    *,
    owner: AdminUser,
    offer: ProductOffer,
    payload: CatalogLifecycleUpdate,
) -> tuple[ProductOffer, bool]:
    changed = offer.is_active != payload.is_active
    if changed:
        offer.is_active = payload.is_active
        _audit(
            db,
            owner=owner,
            action=(
                "catalog.offer.activate"
                if payload.is_active
                else "catalog.offer.deactivate"
            ),
            resource_type="product_offer",
            resource_id=offer.id,
            description=(
                f"Offer {'diaktifkan' if payload.is_active else 'dinonaktifkan'}: "
                f"{offer.slug}"
            ),
            details={"offer_id": offer.id, "is_active": payload.is_active},
        )

    db.commit()
    db.refresh(offer)
    return offer, changed
