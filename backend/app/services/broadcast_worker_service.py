import time
from collections.abc import Callable
from datetime import (
    datetime,
    timezone,
)
from typing import Any

from sqlalchemy import (
    func,
    select,
    update,
)
from sqlalchemy.orm import Session

from app.models import (
    BotBlocklist,
    BroadcastJob,
    BroadcastJobRecipient,
)
from app.services.broadcast_sender_service import (
    BroadcastPartialDeliveryError,
    BroadcastSendResult,
    BroadcastSnapshotInvalidError,
    send_broadcast_snapshot,
)
from app.services.broadcast_chat_targets_service import (
    inspect_broadcast_chat_target,
)
from app.services.telegram_api_client import (
    TelegramApiClient,
    TelegramApiError,
)


class RecipientBlockedDuringRetryError(
    Exception
):
    """Recipient menjadi terblokir di tengah retry.

    Ditembakkan oleh pengecekan blocklist sebelum
    SETIAP percobaan kirim, termasuk percobaan ulang
    setelah RetryAfter/backoff. Caller
    ``process_broadcast_recipient`` menangkap error ini
    dan menandai recipient sebagai ``skipped``, bukan
    ``failed`` dan bukan ``sent``.

    Sengaja BUKAN ``TelegramApiError`` supaya tidak
    pernah dianggap sebagai error Telegram yang dapat
    di-retry: tidak boleh ada percobaan kirim tambahan.
    """


class RecipientChatIneligibleDuringSendError(Exception):
    """Chat lost strict-green eligibility before an actual send attempt."""


def is_retryable_telegram_error(
    exc: TelegramApiError,
) -> bool:
    # Hanya 429 yang aman di-retry otomatis.
    #
    # Network error / 5xx bersifat ambigu:
    # Telegram mungkin sudah menerima pesan,
    # tetapi response gagal diterima worker.
    # Retry otomatis berisiko mengirim duplikat.
    return exc.error_code == 429


def calculate_retry_delay(
    *,
    exc: TelegramApiError,
    attempt: int,
    base_seconds: float,
) -> float:
    if (
        exc.retry_after is not None
        and exc.retry_after > 0
    ):
        return float(
            exc.retry_after
        )

    multiplier = max(
        attempt,
        1,
    )

    return (
        base_seconds
        * multiplier
    )


def send_with_retry(
    *,
    send_once: Callable[[], Any],
    max_attempts: int,
    retry_base_seconds: float,
    before_attempt: Callable[[], None] | None = None,
) -> Any:
    """Kirim dengan retry aman untuk Telegram 429.

    ``before_attempt`` dijalankan SEBELUM setiap
    percobaan kirim yang sesungguhnya, termasuk
    percobaan ulang setelah backoff. Caller memakai hook
    itu untuk mengecek ulang blocklist secara live,
    sehingga recipient yang diblokir SAAT backoff tidak
    pernah menerima kiriman tambahan.

    Semantik retry untuk recipient yang tidak diblokir
    tidak berubah.
    """
    if max_attempts <= 0:
        raise ValueError(
            "max_attempts harus > 0"
        )

    attempt = 0

    while True:
        attempt += 1

        if before_attempt is not None:
            before_attempt()

        try:
            return send_once()

        except TelegramApiError as exc:
            if (
                attempt >= max_attempts
                or not is_retryable_telegram_error(
                    exc
                )
            ):
                raise

            delay = calculate_retry_delay(
                exc=exc,
                attempt=attempt,
                base_seconds=(
                    retry_base_seconds
                ),
            )

            time.sleep(
                delay
            )


def claim_next_broadcast_job(
    db: Session,
) -> BroadcastJob | None:
    job = db.scalar(
        select(
            BroadcastJob
        )
        .where(
            BroadcastJob.status.in_(
                [
                    "planned",
                    "processing",
                ]
            ),
            BroadcastJob.execution_requested_at
            .is_not(None),
        )
        .order_by(
            BroadcastJob.id.asc()
        )
        .with_for_update(
            skip_locked=True
        )
        .limit(1)
    )

    if job is None:
        return None

    if job.status == "planned":
        job.status = "processing"

        if job.started_at is None:
            job.started_at = datetime.now(
                timezone.utc
            )

        db.flush()

    return job


def claim_next_broadcast_recipient(
    db: Session,
    *,
    job_id: int,
) -> BroadcastJobRecipient | None:
    recipient = db.scalar(
        select(
            BroadcastJobRecipient
        )
        .where(
            BroadcastJobRecipient.job_id
            == job_id,

            BroadcastJobRecipient.status
            == "planned",
        )
        .order_by(
            BroadcastJobRecipient.id.asc()
        )
        .with_for_update(
            skip_locked=True
        )
        .limit(1)
    )

    if recipient is None:
        return None

    recipient.status = "sending"
    recipient.last_error = None

    db.flush()

    return recipient


def recover_stuck_broadcast_recipients(
    db: Session,
) -> int:
    result = db.execute(
        update(
            BroadcastJobRecipient
        )
        .where(
            BroadcastJobRecipient.status
            == "sending"
        )
        .values(
            status="failed",
            last_error=(
                "UNCERTAIN_DELIVERY: worker berhenti "
                "saat recipient berstatus sending; "
                "tidak dikirim ulang otomatis untuk "
                "mencegah duplikat."
            ),
        )
    )

    return int(
        result.rowcount or 0
    )


def mark_broadcast_recipient_sent(
    *,
    recipient: BroadcastJobRecipient,
) -> None:
    recipient.status = "sent"
    recipient.last_error = None
    recipient.sent_at = datetime.now(
        timezone.utc
    )


def mark_broadcast_recipient_partial(
    *,
    recipient: BroadcastJobRecipient,
    error: Exception,
    completed_parts: int,
    total_parts: int,
) -> None:
    """Recipient sebagian terkirim, sisanya gagal.

    Status tetap ``failed`` supaya counter koheren dan
    TIDAK ada retry otomatis (retry akan menduplikasi
    bagian yang sudah diterima). ``sent_at`` diisi
    supaya jejak waktu kirim nyata tetap terlihat.
    """
    recipient.status = "failed"
    recipient.sent_at = datetime.now(
        timezone.utc
    )

    message = str(error).strip()

    detail = (
        "PARTIAL_DELIVERY: "
        f"{completed_parts}/{total_parts} "
        "bagian Telegram terkirim, "
        "sisanya gagal; TIDAK dikirim ulang "
        "otomatis untuk mencegah duplikat. "
    )

    if message:
        detail += message[:2000]

    else:
        detail += error.__class__.__name__

    recipient.last_error = detail[:2000]


def mark_broadcast_recipient_failed(
    *,
    recipient: BroadcastJobRecipient,
    error: Exception,
) -> None:
    recipient.status = "failed"
    recipient.sent_at = None

    message = str(
        error
    ).strip()

    recipient.last_error = (
        message[:2000]
        if message
        else error.__class__.__name__
    )


def mark_broadcast_recipient_skipped(
    *,
    recipient: BroadcastJobRecipient,
    reason: str,
) -> None:
    recipient.status = "skipped"
    recipient.last_error = reason
    recipient.sent_at = None


def is_user_blocked_now(
    db: Session,
    *,
    user_id: int,
) -> bool:
    return db.scalar(
        select(
            BotBlocklist.user_id
        ).where(
            BotBlocklist.user_id
            == user_id,
            BotBlocklist.is_blocked
            .is_(True),
        )
    ) is not None


def refresh_broadcast_job_counters(
    db: Session,
    *,
    job: BroadcastJob,
) -> BroadcastJob:
    rows = db.execute(
        select(
            BroadcastJobRecipient.status,
            func.count(
                BroadcastJobRecipient.id
            ),
        )
        .where(
            BroadcastJobRecipient.job_id
            == job.id
        )
        .group_by(
            BroadcastJobRecipient.status
        )
    ).all()

    counts = {
        status: count
        for status, count in rows
    }

    job.sent_count = int(
        counts.get(
            "sent",
            0,
        )
    )

    job.failed_count = int(
        counts.get(
            "failed",
            0,
        )
    )

    job.skipped_count = int(
        counts.get(
            "skipped",
            0,
        )
    )

    unfinished = (
        int(
            counts.get(
                "planned",
                0,
            )
        )
        + int(
            counts.get(
                "sending",
                0,
            )
        )
    )

    if (
        unfinished == 0
        and job.status
        != "cancelled"
    ):
        job.status = (
            "failed"
            if job.failed_count > 0
            else "completed"
        )

        job.completed_at = (
            datetime.now(
                timezone.utc
            )
        )

    db.flush()

    return job


def process_broadcast_recipient(
    *,
    db: Session,
    client: TelegramApiClient,
    job: BroadcastJob,
    recipient: BroadcastJobRecipient,
    max_attempts: int,
    retry_base_seconds: float,
) -> bool:
    target_type = recipient.target_type or "user"

    if target_type not in {"user", "chat"}:
        mark_broadcast_recipient_failed(
            recipient=recipient,
            error=BroadcastSnapshotInvalidError("Recipient target_type tidak valid."),
        )
        return False

    if target_type == "chat":
        if recipient.chat_id is None or recipient.chat_id == 0:
            mark_broadcast_recipient_failed(
                recipient=recipient,
                error=BroadcastSnapshotInvalidError("Recipient chat_id tidak valid."),
            )
            return False

        def guard_chat_eligible() -> None:
            snapshot = inspect_broadcast_chat_target(
                client=client,
                candidate={
                    "configured_chat_id": recipient.chat_id,
                    "username": None,
                    "title": (
                        (recipient.target_snapshot or {}).get("title")
                        or f"Chat {recipient.chat_id}"
                    ),
                    "sources": list(
                        (recipient.target_snapshot or {}).get("sources") or []
                    ),
                },
            )
            if snapshot.get("eligible") is not True:
                raise RecipientChatIneligibleDuringSendError(
                    "CHAT_INELIGIBLE_BEFORE_SEND: "
                    f"{snapshot.get('reason_code')}: {snapshot.get('reason')}"
                )

        def send_chat_once() -> BroadcastSendResult:
            return send_broadcast_snapshot(
                client=client,
                chat_id=recipient.chat_id,
                media_type=job.media_type,
                file_id=job.file_id,
                caption=job.caption,
                button_text=job.button_text,
                button_url=job.button_url,
            )

        before_attempt = guard_chat_eligible
        send_once = send_chat_once
    else:
        if recipient.user_id is None:
            mark_broadcast_recipient_failed(
                recipient=recipient,
                error=BroadcastSnapshotInvalidError("Recipient user_id tidak valid."),
            )
            return False

    if target_type == "user" and is_user_blocked_now(
        db, user_id=recipient.user_id
    ):
        mark_broadcast_recipient_skipped(
            recipient=recipient,
            reason=(
                "BLOCKED_BEFORE_SEND: user "
                "terblokir saat worker "
                "memproses."
            ),
        )
        return False

    def guard_not_blocked() -> None:
        """Cek live blocklist tepat sebelum tiap kirim.

        Dipanggil ulang untuk setiap attempt, jadi
        blocklist yang dikomit oleh session lain saat
        backoff RetryAfter langsung menghentikan retry
        sebelum Telegram dipanggil lagi.
        """
        if is_user_blocked_now(
            db, user_id=recipient.user_id
        ):
            raise RecipientBlockedDuringRetryError(
                "BLOCKED_BEFORE_RETRY: user "
                "terblokir setelah backoff "
                "sebelum attempt Telegram "
                "berikutnya."
            )

    if target_type == "user":
        def send_user_once() -> BroadcastSendResult:
            return send_broadcast_snapshot(
                client=client,
                user_id=recipient.user_id,
                media_type=job.media_type,
                file_id=job.file_id,
                caption=job.caption,
                button_text=job.button_text,
                button_url=job.button_url,
            )

        before_attempt = guard_not_blocked
        send_once = send_user_once

    try:
        result = send_with_retry(
            send_once=send_once,
            max_attempts=max_attempts,
            retry_base_seconds=(
                retry_base_seconds
            ),
            before_attempt=before_attempt,
        )

    except RecipientChatIneligibleDuringSendError as exc:
        mark_broadcast_recipient_skipped(
            recipient=recipient,
            reason=str(exc),
        )
        return False

    except RecipientBlockedDuringRetryError as exc:
        # Tidak ada kiriman tambahan setelah block.
        # Recipient tetap belum pernah sukses terkirim,
        # jadi statusnya skipped dan sent_at tetap NULL.
        mark_broadcast_recipient_skipped(
            recipient=recipient,
            reason=str(exc),
        )

        return False

    except BroadcastPartialDeliveryError as exc:
        # Media/sebagian teks sudah benar-benar terkirim,
        # sisanya gagal. Recipient TIDAK boleh ditandai
        # sent (tidak lengkap) dan TIDAK boleh dikirim
        # ulang otomatis (akan menduplikasi bagian awal).
        mark_broadcast_recipient_partial(
            recipient=recipient,
            error=exc,
            completed_parts=(
                exc.completed_parts
            ),
            total_parts=exc.total_parts,
        )

        return False

    except (
        TelegramApiError,
        BroadcastSnapshotInvalidError,
    ) as exc:
        mark_broadcast_recipient_failed(
            recipient=recipient,
            error=exc,
        )

        return False

    # Delivery result boleh sukses PENUH, atau sebagian
    # (multipart). Kegagalan sebagian tidak pernah
    # dilaporkan sebagai sukses.
    #
    # Snapshot mengembalikan ``BroadcastSendResult``.
    # Selain itu (mis. test double yang mengembalikan
    # dict mentah) diperlakukan sebagai satu bagian yang
    # sukses, sama seperti kontrak lama.
    fully_delivered = (
        result is None
        or not isinstance(
            result,
            BroadcastSendResult,
        )
        or result.fully_delivered
    )

    if fully_delivered:
        mark_broadcast_recipient_sent(
            recipient=recipient,
        )

        return True

    # Sampai titik ini snapshot mengembalikan
    # ``BroadcastSendResult`` yang TIDAK fully delivered
    # (mis. ``follow_up_required``). Ini hanya mungkin
    # jika sender mengembalikan hasil tanpa melempar
    # error, jadi ditangani sebagai hasil parsial yang
    # jujur.
    mark_broadcast_recipient_partial(
        recipient=recipient,
        error=BroadcastPartialDeliveryError(
            completed_parts=(
                result.completed_part_count
            ),
            total_parts=result.part_count,
            cause=RuntimeError(
                "Sebagian bagian broadcast "
                "tidak terkirim."
            ),
        ),
        completed_parts=(
            result.completed_part_count
        ),
        total_parts=result.part_count,
    )

    return False
