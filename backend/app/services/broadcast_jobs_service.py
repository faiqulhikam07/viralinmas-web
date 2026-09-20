import hashlib
import json
from datetime import (
    datetime,
    timezone,
)

from sqlalchemy import (
    select,
    update,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    AdminUser,
    AuditLog,
    BotBlocklist,
    BroadcastJob,
    BroadcastJobRecipient,
    BroadcastTemplate,
    PaymentBotAdmin,
    PaymentTransaction,
    PaymentUser,
    VipEntitlement,
    VipPackage,
)
from app.models.vip_entitlement import (
    active_entitlement_predicate,
)
from app.schemas.broadcast_jobs import (
    BroadcastJobData,
    BroadcastJobPlanRequest,
)
from app.services.broadcast_chat_targets_service import (
    discover_broadcast_chat_targets,
)
from app.services.telegram_api_client import TelegramApiClient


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


class BroadcastLegacyDispatchDisabledError(Exception):
    pass


class BroadcastPackageNotFoundError(
    Exception
):
    pass


class BroadcastIdempotencyConflictError(
    Exception
):
    def __init__(
        self,
        existing: BroadcastJob,
    ):
        self.existing = existing
        super().__init__(
            "Idempotency key sudah "
            "digunakan dengan payload "
            "berbeda."
        )


class BroadcastChatTargetsInvalidError(Exception):
    def __init__(self, invalid_targets: list[dict]):
        self.invalid_targets = invalid_targets
        super().__init__(
            "Satu atau lebih channel/grup tidak lagi memenuhi strict-green eligibility."
        )


# SQLSTATE 23505 = unique_violation.
UNIQUE_VIOLATION_SQLSTATE = "23505"

# Satu-satunya constraint yang boleh
# diklasifikasikan sebagai idempotency
# replay/conflict.
IDEMPOTENCY_UNIQUE_CONSTRAINT = (
    "uq_broadcast_jobs_idempotency_key"
)


def _extract_sqlstate(
    orig,
) -> str | None:
    """SQLSTATE dari DBAPI error.

    psycopg3 memakai ``sqlstate``, psycopg2
    memakai ``pgcode``.
    """
    for attribute in (
        "sqlstate",
        "pgcode",
    ):
        value = getattr(
            orig,
            attribute,
            None,
        )

        if value:
            return str(value)

    return None


def _extract_constraint_name(
    orig,
) -> str | None:
    """Nama constraint dari diagnostics DBAPI."""
    diag = getattr(
        orig,
        "diag",
        None,
    )

    value = getattr(
        diag,
        "constraint_name",
        None,
    )

    if value:
        return str(value)

    return None


def _is_idempotency_unique_violation(
    exc: IntegrityError,
) -> bool:
    """True hanya untuk unique violation pada
    idempotency key broadcast job.

    Klasifikasi harus tepat: SQLSTATE 23505 DAN
    constraint uq_broadcast_jobs_idempotency_key.
    IntegrityError lain (CHECK, FK, unique lain,
    NOT NULL) bukan idempotency collision dan
    wajib di-raise ulang supaya bug nyata tidak
    tersembunyi sebagai replay.

    Backend yang tidak melaporkan SQLSTATE dan
    nama constraint (misalnya SQLite) sengaja
    dianggap TIDAK cocok: fail closed.
    """
    orig = getattr(
        exc,
        "orig",
        None,
    )

    if orig is None:
        return False

    if (
        _extract_sqlstate(orig)
        != UNIQUE_VIOLATION_SQLSTATE
    ):
        return False

    return (
        _extract_constraint_name(orig)
        == IDEMPOTENCY_UNIQUE_CONSTRAINT
    )


def _fingerprints_match(
    payload: BroadcastJobPlanRequest,
    existing: BroadcastJob,
) -> bool:
    return (
        payload.template_id
        == existing.template_id
        and payload.audience
        == existing.audience
        and payload.audience_package_id
        == existing.audience_package_id
        and payload.reason.strip()
        == existing.reason
        and target_fingerprint_for_payload(payload)
        == existing.target_fingerprint
    )


def target_fingerprint_for_payload(
    payload: BroadcastJobPlanRequest,
) -> str | None:
    if payload.audience != "channel_group":
        return None
    canonical = json.dumps(
        sorted(set(payload.chat_ids)),
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def serialize_broadcast_job(
    row: BroadcastJob,
) -> BroadcastJobData:
    return BroadcastJobData(
        id=row.id,
        template_id=row.template_id,
        audience=row.audience,
        audience_package_id=(
            row.audience_package_id
        ),
        target_fingerprint=row.target_fingerprint,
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


def _blocked_user_subquery():
    return (
        select(
            BotBlocklist.user_id
        )
        .where(
            BotBlocklist.is_blocked.is_(
                True
            )
        )
    )


def _staff_user_subquery():
    return (
        select(
            PaymentBotAdmin.id
        )
    )


def build_recipient_query(
    audience: str,
    *,
    package_id: int | None = None,
):
    """Query recipient untuk sebuah audience.

    PAY-022: `pending` dan `package` BUKAN bagian dari write contract
    baru (lihat `BroadcastPlanAudienceValue`); keduanya dipertahankan di
    sini semata-mata untuk kompatibilitas legacy/read dan historical
    derivation, sehingga data lama tidak perlu di-rewrite dan planned job
    lama tetap dapat diaudit. Jangan dipakai untuk NEW broadcast job.
    """
    blocked = _blocked_user_subquery()
    staff = _staff_user_subquery()

    # Audience "pending" diturunkan langsung
    # dari transactions.user_id, bukan dari
    # intersection dengan tabel users.
    # Row users tidak dijamin ada oleh DB,
    # sehingga pending recipient bisa hilang
    # secara diam-diam jika dijoin ke users.
    if audience == "pending":
        return (
            select(
                PaymentTransaction.user_id
            )
            .where(
                PaymentTransaction.status
                == "pending",
                PaymentTransaction.user_id
                .is_not(None),
                PaymentTransaction.user_id
                > 0,
                PaymentTransaction.user_id
                .not_in(blocked),
                PaymentTransaction.user_id
                .not_in(staff),
            )
            .distinct()
            .order_by(
                PaymentTransaction.user_id
            )
        )

    query = (
        select(
            PaymentUser.user_id
        )
        .where(
            PaymentUser.user_id
            > 0,
            PaymentUser.user_id.not_in(
                blocked
            ),
            PaymentUser.user_id.not_in(
                staff
            ),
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

    elif audience == "package":
        active_pkg_uids = (
            select(
                VipEntitlement.user_id
            )
            .where(
                VipEntitlement.package_id
                == package_id,
                active_entitlement_predicate(),
            )
        )

        query = (
            query
            .where(
                PaymentUser.user_id.in_(
                    active_pkg_uids
                )
            )
            .distinct()
        )

    return query.order_by(
        PaymentUser.user_id
    )


def resolve_recipient_ids(
    db: Session,
    audience: str,
    *,
    package_id: int | None = None,
) -> list[int]:
    return list(
        db.scalars(
            build_recipient_query(
                audience,
                package_id=package_id,
            )
        ).all()
    )


def create_broadcast_job(
    *,
    db: Session,
    owner: AdminUser,
    payload: BroadcastJobPlanRequest,
    telegram_client: TelegramApiClient | None = None,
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
        if not _fingerprints_match(
            payload, existing
        ):
            raise (
                BroadcastIdempotencyConflictError(
                    existing=existing
                )
            )
        return existing, False

    template = db.get(
        BroadcastTemplate,
        payload.template_id,
    )

    if template is None:
        raise BroadcastTemplateNotFoundError()

    if (
        payload.audience == "package"
        and payload.audience_package_id
        is not None
    ):
        # Legacy path: write contract baru menolak `package`, jadi cabang
        # ini hanya dapat tercapai lewat pemanggil service langsung
        # (mis. rehearsal historical). Tetap dipertahankan supaya package
        # yang tidak ada tidak pernah menghasilkan job dengan recipient
        # kosong secara diam-diam.
        pkg_exists = db.scalar(
            select(
                VipPackage.id
            ).where(
                VipPackage.id
                == payload.audience_package_id
            )
        )

        if pkg_exists is None:
            raise (
                BroadcastPackageNotFoundError()
            )

    target_fingerprint = target_fingerprint_for_payload(payload)
    chat_snapshots: list[dict] = []
    recipient_ids: list[int] = []
    if payload.audience == "channel_group":
        if telegram_client is None:
            raise ValueError("Telegram client wajib untuk audience channel_group.")
        discovered = discover_broadcast_chat_targets(
            db=db,
            client=telegram_client,
        )
        by_id = {
            item["chat_id"]: item
            for item in discovered
            if isinstance(item.get("chat_id"), int)
        }
        invalid_targets: list[dict] = []
        for chat_id in payload.chat_ids:
            item = by_id.get(chat_id)
            if item is None:
                invalid_targets.append({
                    "chat_id": chat_id,
                    "reason_code": "not_in_registry",
                    "reason": "Target tidak ditemukan pada registry Web aktif.",
                })
            elif item.get("eligible") is not True:
                invalid_targets.append({
                    "chat_id": chat_id,
                    "reason_code": item.get("reason_code"),
                    "reason": item.get("reason"),
                })
            else:
                chat_snapshots.append(item)
        if invalid_targets:
            raise BroadcastChatTargetsInvalidError(invalid_targets)
    else:
        recipient_ids = resolve_recipient_ids(
            db,
            payload.audience,
            package_id=payload.audience_package_id,
        )

    target_count = len(chat_snapshots) if chat_snapshots else len(recipient_ids)

    row = BroadcastJob(
        idempotency_key=(
            payload.idempotency_key
        ),
        template_id=template.id,
        audience=payload.audience,
        audience_package_id=(
            payload.audience_package_id
        ),
        target_fingerprint=target_fingerprint,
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
        target_count=target_count,
        sent_count=0,
        failed_count=0,
        skipped_count=0,
        created_by=owner.id,
        reason=payload.reason,
    )

    try:
        # SAVEPOINT: unique collision pada
        # idempotency_key hanya membatalkan
        # nested transaction, bukan seluruh
        # transaction pemanggil. Session
        # tetap dapat dipakai untuk membaca
        # winner dan melanjutkan pekerjaan.
        with db.begin_nested():
            db.add(row)
            db.flush()

            if recipient_ids:
                db.add_all(
                    [
                        BroadcastJobRecipient(
                            job_id=row.id,
                            target_type="user",
                            user_id=user_id,
                            status="planned",
                        )
                        for user_id
                        in recipient_ids
                    ]
                )

            if chat_snapshots:
                db.add_all(
                    [
                        BroadcastJobRecipient(
                            job_id=row.id,
                            target_type="chat",
                            user_id=None,
                            chat_id=item["chat_id"],
                            target_snapshot=item,
                            status="planned",
                        )
                        for item in chat_snapshots
                    ]
                )

            audit_details: dict = {
                "audience":
                    payload.audience,
                "target_count":
                    target_count,
                "reason":
                    payload.reason,
                "telegram_api_called":
                    False,
            }

            if (
                payload.audience_package_id
                is not None
            ):
                audit_details[
                    "audience_package_id"
                ] = payload.audience_package_id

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
                    details=audit_details,
                )
            )

    except IntegrityError as exc:
        # Nested transaction sudah rollback ke
        # SAVEPOINT. Outer transaction masih
        # hidup, jadi winner dapat dibaca
        # tanpa membuang pekerjaan lain.
        #
        # Hanya unique violation pada
        # uq_broadcast_jobs_idempotency_key yang
        # boleh diperlakukan sebagai idempotency
        # collision. IntegrityError lain adalah
        # bug/kondisi berbeda dan harus naik.
        if not _is_idempotency_unique_violation(
            exc
        ):
            raise

        winner = db.scalar(
            select(
                BroadcastJob
            ).where(
                BroadcastJob.idempotency_key
                == payload.idempotency_key
            )
        )

        if winner is None:
            raise

        if not _fingerprints_match(
            payload, winner
        ):
            raise (
                BroadcastIdempotencyConflictError(
                    existing=winner
                )
            )

        return winner, False

    except Exception:
        db.rollback()
        raise

    try:
        db.commit()
        db.refresh(row)

        return row, True

    except IntegrityError:
        # uq_broadcast_jobs_idempotency_key
        # non-deferrable, sehingga collision
        # idempotency SELALU muncul saat flush di
        # dalam SAVEPOINT di atas, bukan di sini.
        #
        # IntegrityError pada commit akhir karena
        # itu tidak boleh diklasifikasikan sebagai
        # idempotency replay/conflict. Rollback
        # hanya untuk membersihkan transaction
        # yang sudah gagal di server, lalu error
        # asli dinaikkan apa adanya.
        db.rollback()
        raise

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

    if locked_job.audience in {"pending", "package"}:
        raise BroadcastLegacyDispatchDisabledError()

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
    # Lock dulu, baru validasi state.
    #
    # Tanpa lock, cancel bisa membaca status ``planned``
    # yang sudah basi sementara worker bersamaan
    # meng-claim job yang sama (planned -> processing).
    # Lock membuat keputusan transisi terjadi pada state
    # yang benar-benar terbaru, sehingga cancel tidak
    # pernah menimpa job yang sedang dikirim.
    locked_job = db.scalar(
        select(
            BroadcastJob
        )
        .where(
            BroadcastJob.id == job.id
        )
        .with_for_update()
    )

    if locked_job is None:
        raise BroadcastJobNotFoundError()

    # Fail closed: hanya job yang BELUM mulai dikirim
    # (``planned``) yang boleh dibatalkan. ``processing``
    # berarti worker mungkin sudah memulai pengiriman dan
    # sebagian recipient bisa sudah ``sent``; membatalkan
    # di sana akan membuat counter dan lifecycle menyesatkan.
    if locked_job.status != "planned":
        raise (
            BroadcastJobInvalidStateError()
        )

    now = datetime.now(
        timezone.utc
    )

    locked_job.status = "cancelled"
    locked_job.cancelled_at = now

    try:
        result = db.execute(
            update(
                BroadcastJobRecipient
            )
            .where(
                BroadcastJobRecipient.job_id
                == locked_job.id,
                BroadcastJobRecipient.status
                == "planned",
            )
            .values(
                status="skipped"
            )
        )

        # Hanya recipient ``planned`` yang berubah menjadi
        # ``skipped``. Recipient yang sudah ``sent``,
        # ``failed``, atau ``skipped`` TIDAK disentuh, jadi
        # counter tidak menimpa hasil nyata.
        newly_skipped = int(
            getattr(
                result,
                "rowcount",
                None,
            )
            or 0
        )

        locked_job.skipped_count = (
            newly_skipped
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
                resource_id=str(
                    locked_job.id
                ),
                description=(
                    "Broadcast job dibatalkan."
                ),
                details={
                    "reason": reason,
                    "target_count": (
                        locked_job.target_count
                    ),
                    "skipped_count": (
                        newly_skipped
                    ),
                    "telegram_api_called":
                        False,
                },
            )
        )

        db.commit()
        db.refresh(locked_job)

        return locked_job

    except Exception:
        db.rollback()
        raise
