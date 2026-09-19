from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    AdminUser,
    AuditLog,
    BotDefinition,
    BotDefinitionRelease,
    BotInstance,
    Customer,
)
from app.schemas.bot_instance import (
    BotInstanceCreate,
    BotInstanceUpdate,
)


class BotInstanceNotFoundError(Exception):
    pass


class BotInstanceConflictError(Exception):
    pass


class BotInstanceValidationError(Exception):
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


def get_instance(db: Session, instance_id: int) -> BotInstance:
    instance = db.get(BotInstance, instance_id)
    if instance is None:
        raise BotInstanceNotFoundError("BotInstance tidak ditemukan.")
    return instance


def list_instances(
    db: Session,
    *,
    ownership: str | None = None,
    customer_id: int | None = None,
    definition_id: int | None = None,
    is_active: bool | None = None,
) -> list[BotInstance]:
    stmt = select(BotInstance).order_by(BotInstance.id)
    if ownership is not None:
        stmt = stmt.where(BotInstance.ownership == ownership)
    if customer_id is not None:
        stmt = stmt.where(BotInstance.customer_id == customer_id)
    if definition_id is not None:
        stmt = stmt.where(BotInstance.definition_id == definition_id)
    if is_active is not None:
        stmt = stmt.where(BotInstance.is_active == is_active)
    return list(db.scalars(stmt).all())


def create_instance(
    db: Session,
    *,
    owner: AdminUser,
    payload: BotInstanceCreate,
) -> BotInstance:
    if db.scalar(select(BotInstance.id).where(BotInstance.instance_key == payload.instance_key)):
        raise BotInstanceConflictError(f"Instance key '{payload.instance_key}' sudah digunakan.")

    definition = db.get(BotDefinition, payload.definition_id)
    if definition is None:
        raise BotInstanceNotFoundError("BotDefinition tidak ditemukan.")
    if not definition.is_active:
        raise BotInstanceValidationError("BotDefinition tidak aktif.")

    release = None
    if payload.release_id is not None:
        release = db.get(BotDefinitionRelease, payload.release_id)
        if release is None:
            raise BotInstanceNotFoundError("Release tidak ditemukan.")
        if release.definition_id != payload.definition_id:
            raise BotInstanceValidationError("Release tidak milik definition ini.")
        if not release.is_active:
            raise BotInstanceValidationError("Release tidak aktif.")

    if payload.ownership.value == "customer":
        customer = db.get(Customer, payload.customer_id)
        if customer is None:
            raise BotInstanceValidationError("Customer tidak ditemukan.")
        if not customer.is_active:
            raise BotInstanceValidationError("Customer tidak aktif.")

    instance = BotInstance(
        instance_key=payload.instance_key,
        definition_id=payload.definition_id,
        release_id=payload.release_id,
        ownership=payload.ownership,
        customer_id=payload.customer_id,
    )
    db.add(instance)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise BotInstanceConflictError(f"Instance key '{payload.instance_key}' sudah digunakan.")

    _audit(
        db,
        owner=owner,
        action="rental.bot_instance.create",
        resource_type="bot_instance",
        resource_id=instance.id,
        description=f"BotInstance dibuat: {instance.instance_key}",
        details={
            "instance_id": instance.id,
            "instance_key": instance.instance_key,
            "definition_id": instance.definition_id,
            "release_id": instance.release_id,
            "ownership": instance.ownership.value,
            "customer_id": instance.customer_id,
        },
    )
    db.commit()
    db.refresh(instance)
    return instance


def update_instance(
    db: Session,
    *,
    owner: AdminUser,
    instance: BotInstance,
    payload: BotInstanceUpdate,
) -> tuple[BotInstance, bool]:
    changed = instance.is_active != payload.is_active
    if changed:
        instance.is_active = payload.is_active
        action = (
            "rental.bot_instance.activate"
            if payload.is_active
            else "rental.bot_instance.deactivate"
        )
        _audit(
            db,
            owner=owner,
            action=action,
            resource_type="bot_instance",
            resource_id=instance.id,
            description=(
                f"BotInstance {'diaktifkan' if payload.is_active else 'dinonaktifkan'}: "
                f"{instance.instance_key}"
            ),
            details={
                "instance_id": instance.id,
                "is_active": payload.is_active,
            },
        )
    db.commit()
    db.refresh(instance)
    return instance, changed