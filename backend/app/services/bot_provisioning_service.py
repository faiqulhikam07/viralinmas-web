import re
from datetime import datetime, timezone
from hashlib import sha256

from sqlalchemy import and_, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    AdminUser,
    AuditLog,
    BotDefinition,
    BotDefinitionRelease,
    BotInstance,
    BotProvisioningJob,
    BotProvisioningJobState,
    CommerceOrder,
    CommerceOrderItem,
    CommerceOrderStatus,
    CommercePurchase,
    CommercePurchaseStatus,
    Customer,
    RentalEntitlement,
    RentalEntitlementStatus,
)
from app.schemas.bot_provisioning import (
    BotProvisioningJobCreate,
)


class BotProvisioningNotFoundError(Exception):
    pass


class BotProvisioningConflictError(Exception):
    pass


class BotProvisioningValidationError(Exception):
    pass


_PUBLIC_REFERENCE_RE = re.compile(r"^RNT-[A-F0-9]{20}$")
_JOB_REFERENCE_RE = re.compile(r"^PRV-[A-F0-9]{20}$")
_ALLOWED_ERROR_CODES = frozenset(
    {
        None,
        "PENDING_EXECUTOR",
        "CANCELLED_BY_OWNER",
        "RETRY_EXHAUSTED",
    }
)
_TERMINAL_STATES = frozenset(
    {
        BotProvisioningJobState.SUCCEEDED,
        BotProvisioningJobState.FAILED,
        BotProvisioningJobState.CANCELLED,
    }
)


def _stable_reference(prefix: str, value: str) -> str:
    digest = sha256(value.encode("utf-8")).hexdigest().upper()
    return f"{prefix}-{digest[:20]}"


def _aware_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _entitlement_is_effectively_active(entitlement: RentalEntitlement) -> bool:
    if entitlement.status is not RentalEntitlementStatus.ACTIVE:
        return False
    return _aware_utc(datetime.now(timezone.utc)) < _aware_utc(entitlement.expires_at)


def _audit(
    db: Session,
    *,
    owner: AdminUser | None,
    action: str,
    resource_type: str,
    resource_id: str,
    details: dict,
) -> None:
    db.add(
        AuditLog(
            admin_user_id=owner.id if owner is not None else None,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            description=f"Rental provisioning: {action.split('.')[-1]}",
            details=details,
        )
    )


def _locked_entitlement(
    db: Session, *, entitlement_id: int
) -> RentalEntitlement | None:
    return db.scalar(
        select(RentalEntitlement)
        .where(RentalEntitlement.id == entitlement_id)
        .execution_options(populate_existing=True)
        .with_for_update()
    )


def _existing_active_job(
    db: Session, *, entitlement_id: int
) -> BotProvisioningJob | None:
    return db.scalar(
        select(BotProvisioningJob)
        .where(
            BotProvisioningJob.rental_entitlement_id == entitlement_id,
            BotProvisioningJob.state.in_(
                [BotProvisioningJobState.PENDING, BotProvisioningJobState.RUNNING]
            ),
        )
        .order_by(BotProvisioningJob.id)
        .execution_options(populate_existing=True)
        .with_for_update()
    )


def _definition_for_product(db: Session, *, product_id: int) -> BotDefinition:
    definition = db.scalar(
        select(BotDefinition).where(
            BotDefinition.product_id == product_id,
            BotDefinition.is_active.is_(True),
        )
    )
    if definition is None:
        raise BotProvisioningValidationError("BotDefinition tidak tersedia.")
    return definition


def _selected_release(
    db: Session, *, definition: BotDefinition, release_id: int | None
) -> BotDefinitionRelease:
    if release_id is not None:
        release = db.scalar(
            select(BotDefinitionRelease)
            .where(BotDefinitionRelease.id == release_id)
            .execution_options(populate_existing=True)
            .with_for_update()
        )
        if release is None:
            raise BotProvisioningNotFoundError("Release tidak ditemukan.")
        if release.definition_id != definition.id:
            raise BotProvisioningValidationError("Release tidak milik definition ini.")
    else:
        release = db.scalar(
            select(BotDefinitionRelease)
            .where(
                BotDefinitionRelease.definition_id == definition.id,
                BotDefinitionRelease.is_current.is_(True),
            )
            .execution_options(populate_existing=True)
            .with_for_update()
        )
        if release is None:
            raise BotProvisioningValidationError("Current release tidak tersedia.")
    if not release.is_active:
        raise BotProvisioningValidationError("Release tidak aktif dan tidak dapat dipilih.")
    return release


def enqueue_provisioning_job(
    db: Session,
    *,
    owner: AdminUser,
    payload: BotProvisioningJobCreate,
) -> tuple[BotProvisioningJob, bool]:
    reference = (payload.entitlement_reference or "").strip().upper()
    if not _PUBLIC_REFERENCE_RE.fullmatch(reference):
        raise BotProvisioningNotFoundError("Rental entitlement tidak ditemukan.")

    entitlement = db.scalar(
        select(RentalEntitlement).where(
            RentalEntitlement.entitlement_reference == reference
        )
    )
    if entitlement is None:
        raise BotProvisioningNotFoundError("Rental entitlement tidak ditemukan.")

    locked = _locked_entitlement(db, entitlement_id=entitlement.id)
    if locked is None:
        raise BotProvisioningNotFoundError("Rental entitlement tidak ditemukan.")
    entitlement = locked

    chain = db.execute(
        select(RentalEntitlement, CommercePurchase, CommerceOrder, CommerceOrderItem)
        .join(
            CommercePurchase,
            and_(
                CommercePurchase.id == RentalEntitlement.purchase_id,
                CommercePurchase.customer_id == RentalEntitlement.customer_id,
                CommercePurchase.order_id == RentalEntitlement.order_id,
                CommercePurchase.product_id == RentalEntitlement.product_id,
                CommercePurchase.plan_id == RentalEntitlement.plan_id,
                CommercePurchase.offer_id == RentalEntitlement.offer_id,
            ),
        )
        .join(
            CommerceOrder,
            and_(
                CommerceOrder.id == CommercePurchase.order_id,
                CommerceOrder.customer_id == CommercePurchase.customer_id,
            ),
        )
        .join(
            CommerceOrderItem,
            and_(
                CommerceOrderItem.id == CommercePurchase.order_item_id,
                CommerceOrderItem.order_id == CommercePurchase.order_id,
                CommerceOrderItem.product_id == CommercePurchase.product_id,
                CommerceOrderItem.plan_id == CommercePurchase.plan_id,
                CommerceOrderItem.offer_id == CommercePurchase.offer_id,
            ),
        )
        .where(
            RentalEntitlement.id == entitlement.id,
            CommercePurchase.status == CommercePurchaseStatus.PAID,
            CommerceOrder.status == CommerceOrderStatus.PAID,
        )
    ).one_or_none()
    if chain is None:
        raise BotProvisioningValidationError("Rental entitlement tidak valid.")
    if not _entitlement_is_effectively_active(entitlement):
        raise BotProvisioningValidationError("Rental entitlement tidak aktif.")

    customer = db.get(Customer, entitlement.customer_id)
    if customer is None or not customer.is_active:
        raise BotProvisioningValidationError("Customer tidak aktif.")

    existing = _existing_active_job(db, entitlement_id=entitlement.id)
    if existing is not None:
        db.commit()
        db.refresh(existing)
        return existing, True

    definition = _definition_for_product(db, product_id=entitlement.product_id)
    release = _selected_release(
        db, definition=definition, release_id=payload.release_id
    )

    job_nonce = db.scalar(
        select(func.count()).select_from(BotProvisioningJob).where(
            BotProvisioningJob.rental_entitlement_id == entitlement.id
        )
    )
    job = BotProvisioningJob(
        job_reference=_stable_reference(
            "PRV",
            f"{entitlement.entitlement_reference}:PROVISION:{job_nonce}",
        ),
        rental_entitlement_id=entitlement.id,
        customer_id=entitlement.customer_id,
        product_id=entitlement.product_id,
        plan_id=entitlement.plan_id,
        offer_id=entitlement.offer_id,
        bot_definition_id=definition.id,
        selected_release_id=release.id,
        selected_release_version=release.version,
        bot_instance_id=None,
        state=BotProvisioningJobState.PENDING,
        attempt_count=0,
        last_error_code=None,
        requested_by_admin_id=owner.id,
    )
    db.add(job)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        existing = db.scalar(
            select(BotProvisioningJob).where(
                BotProvisioningJob.rental_entitlement_id == entitlement.id,
                BotProvisioningJob.state.in_(
                    [BotProvisioningJobState.PENDING, BotProvisioningJobState.RUNNING]
                ),
            )
        )
        if existing is not None:
            return existing, True
        raise BotProvisioningConflictError("Provisioning request duplikat.") from exc

    _audit(
        db,
        owner=owner,
        action="rental.provisioning.enqueue",
        resource_type="bot_provisioning_job",
        resource_id=job.job_reference,
        details={
            "job_reference": job.job_reference,
            "entitlement_reference": entitlement.entitlement_reference,
            "definition_id": definition.id,
            "selected_release_id": release.id,
            "selected_release_version": release.version,
        },
    )
    db.commit()
    db.refresh(job)
    return job, False


def get_job(db: Session, job_id: int) -> BotProvisioningJob:
    job = db.get(BotProvisioningJob, job_id)
    if job is None:
        raise BotProvisioningNotFoundError("Provisioning job tidak ditemukan.")
    return job


def get_job_by_reference(db: Session, job_reference: str) -> BotProvisioningJob:
    reference = (job_reference or "").strip().upper()
    if not _JOB_REFERENCE_RE.fullmatch(reference):
        raise BotProvisioningNotFoundError("Provisioning job tidak ditemukan.")
    job = db.scalar(
        select(BotProvisioningJob).where(
            BotProvisioningJob.job_reference == reference
        )
    )
    if job is None:
        raise BotProvisioningNotFoundError("Provisioning job tidak ditemukan.")
    return job


def list_jobs(
    db: Session,
    *,
    state: BotProvisioningJobState | None = None,
    rental_entitlement_id: int | None = None,
) -> list[BotProvisioningJob]:
    statement = select(BotProvisioningJob).order_by(BotProvisioningJob.id.desc())
    if state is not None:
        statement = statement.where(BotProvisioningJob.state == state)
    if rental_entitlement_id is not None:
        statement = statement.where(
            BotProvisioningJob.rental_entitlement_id == rental_entitlement_id
        )
    return list(db.scalars(statement).all())


def cancel_pending_job(
    db: Session,
    *,
    owner: AdminUser,
    job: BotProvisioningJob,
) -> tuple[BotProvisioningJob, bool]:
    locked = db.scalar(
        select(BotProvisioningJob)
        .where(BotProvisioningJob.id == job.id)
        .execution_options(populate_existing=True)
        .with_for_update()
    )
    if locked is None:
        raise BotProvisioningNotFoundError("Provisioning job tidak ditemukan.")
    if locked.state is not BotProvisioningJobState.PENDING:
        if locked.bot_instance_id is not None:
            bound = db.get(BotInstance, locked.bot_instance_id)
            if bound is not None:
                raise BotProvisioningValidationError("Job sudah terikat runtime.")
        raise BotProvisioningValidationError("Hanya job PENDING yang dapat dibatalkan.")
    if locked.bot_instance_id is not None:
        raise BotProvisioningValidationError("Job sudah terikat runtime.")
    locked.state = BotProvisioningJobState.CANCELLED
    locked.last_error_code = "CANCELLED_BY_OWNER"
    _audit(
        db,
        owner=owner,
        action="rental.provisioning.cancel",
        resource_type="bot_provisioning_job",
        resource_id=locked.job_reference,
        details={"job_reference": locked.job_reference},
    )
    db.commit()
    db.refresh(locked)
    return locked, True


def sanitize_error_code(value: str | None) -> str | None:
    if value in _ALLOWED_ERROR_CODES:
        return value
    return None
