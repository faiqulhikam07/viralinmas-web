from datetime import (
    datetime,
    timezone,
)

from sqlalchemy import (
    select,
    update,
)
from sqlalchemy.orm import Session

from app.models import (
    AdminUser,
    AuditLog,
    BotBlocklist,
    BroadcastJob,
    BroadcastJobRecipient,
    BroadcastTemplate,
    PaymentUser,
    VipEntitlement,
)
from app.models.vip_entitlement import (
    active_entitlement_predicate,
)
from app.schemas.broadcast_jobs import (
    BroadcastJobData,
    BroadcastJobPlanRequest,
)


class BroadcastJobNotFoundError(
    Exception
):
    pass


class BroadcastTemplateNotFoundError(
    Exception
):
    pass


class BroadcastJobInvalidStateError(
    Exception
):
    pass


def serialize_broadcast_job(
    row: BroadcastJob,
) -> BroadcastJobData:
    return BroadcastJobData(
        id=row.id,
        template_id=row.template_id,
        audience=row.audience,
        status=row.status,
        template_name=row.template_name,
        media_type=row.media_type,
        target_count=row.target_count,
        sent_count=row.sent_count,
        failed_count=row.failed_count,
        skipped_count=row.skipped_count,
        created_by=row.created_by,
        execution_requested_by=(
            row.execution_requested_by
        ),
        reason=row.reason,
        created_at=row.created_at,
        execution_requested_at=(
            row.execution_requested_at
        ),
        started_at=row.started_at,
        completed_at=row.completed_at,
        cancelled_at=row.cancelled_at,
    )


def list_broadcast_jobs(
    db: Session,
) -> list[BroadcastJob]:
    return list(
        db.scalars(
            select(
                BroadcastJob
            ).order_by(
                BroadcastJob.id.desc()
            )
        ).all()
    )


def get_broadcast_job(
    db: Session,
    job_id: int,
) -> BroadcastJob:
    row = db.get(
        BroadcastJob,
        job_id,
    )

    if row is None:
        raise BroadcastJobNotFoundError()

    return row


def build_recipient_query(
    audience: str,
):
    blocked_users = (
        select(
            BotBlocklist.user_id
        )
        .where(
            BotBlocklist.is_blocked.is_(
                True
            )
        )
    )

    query = (
        select(
            PaymentUser.user_id
        )
        .where(
            PaymentUser.user_id.not_in(
                blocked_users
            )
        )
    )

    if audience == "active_members":
        query = (
            query
            .join(
                VipEntitlement,
                VipEntitlement.user_id
                == PaymentUser.user_id,
            )
            .where(
                active_entitlement_predicate()
            )
            .distinct()
        )

    return query.order_by(
        PaymentUser.user_id
    )


def resolve_recipient_ids(
    db: Session,
    audience: str,
) -> list[int]:
    return list(
        db.scalars(
            build_recipient_query(
                audience
            )
        ).all()
    )


def create_broadcast_job(
    *,
    db: Session,
    owner: AdminUser,
    payload: BroadcastJobPlanRequest,
) -> tuple[
    BroadcastJob,
    bool,
]:
    existing = db.scalar(
        select(
            BroadcastJob
        ).where(
            BroadcastJob.idempotency_key
            == payload.idempotency_key
        )
    )

    if existing is not None:
        return existing, False

    template = db.get(
        BroadcastTemplate,
        payload.template_id,
    )

    if template is None:
        raise BroadcastTemplateNotFoundError()

    recipient_ids = (
        resolve_recipient_ids(
            db,
            payload.audience,
        )
    )

    row = BroadcastJob(
        idempotency_key=(
            payload.idempotency_key
        ),
        template_id=template.id,
        audience=payload.audience,
        status="planned",
        template_name=template.name,
        media_type=(
            template.media_type.value
        ),
        file_id=template.file_id,
        caption=template.caption,
        button_text=(
            template.button_text
        ),
        button_url=(
            template.button_url
        ),
        target_count=len(
            recipient_ids
        ),
        sent_count=0,
        failed_count=0,
        skipped_count=0,
        created_by=owner.id,
        reason=payload.reason,
    )

    try:
        db.add(row)
        db.flush()

        if recipient_ids:
            db.add_all(
                [
                    BroadcastJobRecipient(
                        job_id=row.id,
                        user_id=user_id,
                        status="planned",
                    )
                    for user_id
                    in recipient_ids
                ]
            )

        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action=(
                    "payment.broadcast_job."
                    "plan"
                ),
                resource_type=(
                    "broadcast_job"
                ),
                resource_id=str(row.id),
                description=(
                    "Broadcast job direncanakan."
                ),
                details={
                    "audience":
                        payload.audience,
                    "target_count":
                        len(recipient_ids),
                    "reason":
                        payload.reason,
                    "telegram_api_called":
                        False,
                },
            )
        )

        db.commit()
        db.refresh(row)

        return row, True

    except Exception:
        db.rollback()
        raise


def dispatch_broadcast_job(
    *,
    db: Session,
    owner: AdminUser,
    job: BroadcastJob,
    reason: str,
) -> tuple[
    BroadcastJob,
    bool,
]:
    locked_job = db.scalar(
        select(
            BroadcastJob
        )
        .where(
            BroadcastJob.id
            == job.id
        )
        .with_for_update()
    )

    if locked_job is None:
        raise BroadcastJobNotFoundError()

    if locked_job.status != "planned":
        raise BroadcastJobInvalidStateError()

    if (
        locked_job.execution_requested_at
        is not None
    ):
        return locked_job, False

    now = datetime.now(
        timezone.utc
    )

    locked_job.execution_requested_at = now
    locked_job.execution_requested_by = (
        owner.id
    )

    try:
        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action=(
                    "payment.broadcast_job."
                    "dispatch"
                ),
                resource_type=(
                    "broadcast_job"
                ),
                resource_id=str(
                    locked_job.id
                ),
                description=(
                    "Broadcast job "
                    "dikirim ke execution queue."
                ),
                details={
                    "reason": reason,
                    "target_count": (
                        locked_job.target_count
                    ),
                    "telegram_api_called": (
                        False
                    ),
                },
            )
        )

        db.commit()
        db.refresh(
            locked_job
        )

        return locked_job, True

    except Exception:
        db.rollback()
        raise


def cancel_broadcast_job(
    *,
    db: Session,
    owner: AdminUser,
    job: BroadcastJob,
    reason: str,
) -> BroadcastJob:
    if job.status != "planned":
        raise (
            BroadcastJobInvalidStateError()
        )

    now = datetime.now(
        timezone.utc
    )

    job.status = "cancelled"
    job.cancelled_at = now

    try:
        db.execute(
            update(
                BroadcastJobRecipient
            )
            .where(
                BroadcastJobRecipient.job_id
                == job.id,
                BroadcastJobRecipient.status
                == "planned",
            )
            .values(
                status="skipped"
            )
        )

        job.skipped_count = (
            job.target_count
        )

        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action=(
                    "payment.broadcast_job."
                    "cancel"
                ),
                resource_type=(
                    "broadcast_job"
                ),
                resource_id=str(job.id),
                description=(
                    "Broadcast job dibatalkan."
                ),
                details={
                    "reason": reason,
                    "target_count":
                        job.target_count,
                    "telegram_api_called":
                        False,
                },
            )
        )

        db.commit()
        db.refresh(job)

        return job

    except Exception:
        db.rollback()
        raise
