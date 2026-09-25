from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    AdminUser,
    AuditLog,
    BotDefinition,
    BotDefinitionRelease,
    BotInstance,
    BotInstanceReleaseHistory,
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


def get_instance_for_update(db: Session, instance_id: int) -> BotInstance:
    instance = db.scalar(
        select(BotInstance)
        .where(BotInstance.id == instance_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if instance is None:
        raise BotInstanceNotFoundError("BotInstance tidak ditemukan.")
    return instance


def _get_release_locked(db: Session, *, release_id: int) -> BotDefinitionRelease:
    release = db.scalar(
        select(BotDefinitionRelease)
        .where(BotDefinitionRelease.id == release_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if release is None:
        raise BotInstanceNotFoundError("Release tidak ditemukan.")
    return release


def _get_release_for_assignment(
    db: Session, *, release_id: int, definition_id: int
) -> BotDefinitionRelease:
    release = _get_release_locked(db, release_id=release_id)
    if release.definition_id != definition_id:
        raise BotInstanceValidationError("Release tidak milik definition ini.")
    if not release.is_active:
        raise BotInstanceValidationError("Release tidak aktif dan tidak dapat dipilih.")
    return release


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
        release = _get_release_for_assignment(
            db,
            release_id=payload.release_id,
            definition_id=payload.definition_id,
        )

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

    if release is not None:
        db.add(
            BotInstanceReleaseHistory(
                bot_instance_id=instance.id,
                definition_id=instance.definition_id,
                from_release_id=None,
                to_release_id=release.id,
                changed_by_admin_id=owner.id,
            )
        )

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


def assign_release(
    db: Session,
    *,
    owner: AdminUser,
    instance_id: int,
    release_id: int,
) -> tuple[BotInstance, BotDefinitionRelease, bool]:
    instance = get_instance_for_update(db, instance_id)

    if instance.release_id == release_id:
        release = _get_release_locked(db, release_id=release_id)
        if release.definition_id != instance.definition_id:
            raise BotInstanceValidationError("Selected release chain tidak valid.")
        db.commit()
        db.refresh(instance)
        return instance, release, False

    release = _get_release_for_assignment(
        db,
        release_id=release_id,
        definition_id=instance.definition_id,
    )
    previous_release_id = instance.release_id
    instance.release_id = release.id
    db.add(
        BotInstanceReleaseHistory(
            bot_instance_id=instance.id,
            definition_id=instance.definition_id,
            from_release_id=previous_release_id,
            to_release_id=release.id,
            changed_by_admin_id=owner.id,
        )
    )
    _audit(
        db,
        owner=owner,
        action="rental.bot_instance.release.assign",
        resource_type="bot_instance",
        resource_id=instance.id,
        description=f"Selected release BotInstance diubah: {instance.instance_key}",
        details={
            "instance_id": instance.id,
            "definition_id": instance.definition_id,
            "from_release_id": previous_release_id,
            "to_release_id": release.id,
        },
    )
    db.commit()
    db.refresh(instance)
    return instance, release, True


def list_release_history(
    db: Session, *, instance_id: int
) -> list[BotInstanceReleaseHistory]:
    get_instance(db, instance_id)
    return list(
        db.scalars(
            select(BotInstanceReleaseHistory)
            .where(BotInstanceReleaseHistory.bot_instance_id == instance_id)
            .order_by(
                BotInstanceReleaseHistory.created_at,
                BotInstanceReleaseHistory.id,
            )
        ).all()
    )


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
