from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import (
    AdminUser,
    AuditLog,
    BotDefinition,
    BotDefinitionRelease,
    Product,
)
from app.schemas.bot_definition import (
    BotDefinitionCreate,
    BotDefinitionUpdate,
    BotReleaseCreate,
    BotReleaseUpdate,
)


class BotDefinitionNotFoundError(Exception):
    pass


class BotDefinitionConflictError(Exception):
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


def get_definition(db: Session, definition_id: int) -> BotDefinition:
    definition = db.get(BotDefinition, definition_id)
    if definition is None:
        raise BotDefinitionNotFoundError("BotDefinition tidak ditemukan.")
    return definition


def get_release(db: Session, release_id: int) -> BotDefinitionRelease:
    release = db.get(BotDefinitionRelease, release_id)
    if release is None:
        raise BotDefinitionNotFoundError("BotDefinition release tidak ditemukan.")
    return release


def list_definitions(db: Session) -> list[BotDefinition]:
    return list(db.scalars(select(BotDefinition).order_by(BotDefinition.id)).all())


def list_releases(
    db: Session, *, definition_id: int
) -> list[BotDefinitionRelease]:
    get_definition(db, definition_id)
    return list(
        db.scalars(
            select(BotDefinitionRelease)
            .where(BotDefinitionRelease.definition_id == definition_id)
            .order_by(BotDefinitionRelease.id)
        ).all()
    )


def get_current_release(
    db: Session, *, definition_id: int
) -> BotDefinitionRelease | None:
    return db.scalar(
        select(BotDefinitionRelease).where(
            BotDefinitionRelease.definition_id == definition_id,
            BotDefinitionRelease.is_current.is_(True),
        )
    )


def create_definition(
    db: Session,
    *,
    owner: AdminUser,
    payload: BotDefinitionCreate,
) -> BotDefinition:
    if db.scalar(select(BotDefinition.id).where(BotDefinition.key == payload.key)):
        raise BotDefinitionConflictError(
            f"BotDefinition key '{payload.key}' sudah digunakan."
        )
    product = db.get(Product, payload.product_id)
    if product is None:
        raise BotDefinitionNotFoundError("Product tidak ditemukan.")
    if db.scalar(
        select(BotDefinition.id).where(
            BotDefinition.product_id == payload.product_id
        )
    ):
        raise BotDefinitionConflictError(
            "Product sudah memiliki BotDefinition."
        )

    definition = BotDefinition(key=payload.key, product_id=payload.product_id)
    db.add(definition)
    db.flush()
    _audit(
        db,
        owner=owner,
        action="rental.bot_definition.create",
        resource_type="bot_definition",
        resource_id=definition.id,
        description=f"BotDefinition dibuat: {definition.key}",
        details={
            "definition_id": definition.id,
            "key": definition.key,
            "product_id": definition.product_id,
        },
    )
    db.commit()
    db.refresh(definition)
    return definition


def update_definition(
    db: Session,
    *,
    owner: AdminUser,
    definition: BotDefinition,
    payload: BotDefinitionUpdate,
) -> tuple[BotDefinition, bool]:
    changed = definition.is_active != payload.is_active
    if changed:
        definition.is_active = payload.is_active
        action = (
            "rental.bot_definition.activate"
            if payload.is_active
            else "rental.bot_definition.deactivate"
        )
        _audit(
            db,
            owner=owner,
            action=action,
            resource_type="bot_definition",
            resource_id=definition.id,
            description=(
                f"BotDefinition {'diaktifkan' if payload.is_active else 'dinonaktifkan'}: "
                f"{definition.key}"
            ),
            details={
                "definition_id": definition.id,
                "is_active": payload.is_active,
            },
        )
    db.commit()
    db.refresh(definition)
    return definition, changed


def create_release(
    db: Session,
    *,
    owner: AdminUser,
    definition: BotDefinition,
    payload: BotReleaseCreate,
) -> BotDefinitionRelease:
    existing = db.scalar(
        select(BotDefinitionRelease.id).where(
            BotDefinitionRelease.definition_id == definition.id,
            BotDefinitionRelease.version == payload.version,
        )
    )
    if existing:
        raise BotDefinitionConflictError(
            f"Release version '{payload.version}' sudah digunakan pada definition ini."
        )

    if payload.is_current:
        db.execute(
            update(BotDefinitionRelease)
            .where(BotDefinitionRelease.definition_id == definition.id)
            .values(is_current=False)
        )

    release = BotDefinitionRelease(
        definition_id=definition.id,
        version=payload.version,
        runtime_metadata=dict(payload.runtime_metadata),
        is_current=payload.is_current,
    )
    db.add(release)
    db.flush()
    _audit(
        db,
        owner=owner,
        action="rental.bot_release.create",
        resource_type="bot_definition_release",
        resource_id=release.id,
        description=(
            f"BotDefinition release dibuat: {definition.key}@{release.version}"
        ),
        details={
            "release_id": release.id,
            "definition_id": definition.id,
            "version": release.version,
            "is_current": release.is_current,
        },
    )
    db.commit()
    db.refresh(release)
    return release


def update_release(
    db: Session,
    *,
    owner: AdminUser,
    release: BotDefinitionRelease,
    payload: BotReleaseUpdate,
) -> tuple[BotDefinitionRelease, bool]:
    changed: dict = {}
    if payload.runtime_metadata is not None and (
        payload.runtime_metadata != release.runtime_metadata
    ):
        changed["runtime_metadata"] = {
            "from": release.runtime_metadata,
            "to": payload.runtime_metadata,
        }
        release.runtime_metadata = dict(payload.runtime_metadata)
    if payload.is_active is not None and payload.is_active != release.is_active:
        changed["is_active"] = {
            "from": release.is_active,
            "to": payload.is_active,
        }
        release.is_active = payload.is_active
        if not payload.is_active and release.is_current:
            changed["is_current"] = {"from": True, "to": False}
            release.is_current = False
    if payload.is_current is not None and payload.is_current != release.is_current:
        if payload.is_current and not release.is_active:
            raise BotDefinitionConflictError(
                "Release nonaktif tidak dapat dijadikan current."
            )
        if payload.is_current:
            db.execute(
                update(BotDefinitionRelease)
                .where(
                    BotDefinitionRelease.definition_id == release.definition_id,
                    BotDefinitionRelease.id != release.id,
                )
                .values(is_current=False)
            )
        changed["is_current"] = {
            "from": release.is_current,
            "to": payload.is_current,
        }
        release.is_current = payload.is_current

    if changed:
        _audit(
            db,
            owner=owner,
            action="rental.bot_release.update",
            resource_type="bot_definition_release",
            resource_id=release.id,
            description=f"BotDefinition release diperbarui: {release.version}",
            details={
                "release_id": release.id,
                "definition_id": release.definition_id,
                "changed": changed,
            },
        )
    db.commit()
    db.refresh(release)
    return release, bool(changed)
