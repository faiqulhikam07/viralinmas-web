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
    BroadcastJob,
    BroadcastJobRecipient,
)
from app.services.broadcast_sender_service import (
    BroadcastSnapshotInvalidError,
    send_broadcast_snapshot,
)
from app.services.telegram_api_client import (
    TelegramApiClient,
    TelegramApiError,
)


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
) -> Any:
    if max_attempts <= 0:
        raise ValueError(
            "max_attempts harus > 0"
        )

    attempt = 0

    while True:
        attempt += 1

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
    client: TelegramApiClient,
    job: BroadcastJob,
    recipient: BroadcastJobRecipient,
    max_attempts: int,
    retry_base_seconds: float,
) -> bool:
    def send_once():
        return send_broadcast_snapshot(
            client=client,
            user_id=recipient.user_id,
            media_type=job.media_type,
            file_id=job.file_id,
            caption=job.caption,
            button_text=job.button_text,
            button_url=job.button_url,
        )

    try:
        send_with_retry(
            send_once=send_once,
            max_attempts=max_attempts,
            retry_base_seconds=(
                retry_base_seconds
            ),
        )

    except (
        TelegramApiError,
        BroadcastSnapshotInvalidError,
    ) as exc:
        mark_broadcast_recipient_failed(
            recipient=recipient,
            error=exc,
        )

        return False

    mark_broadcast_recipient_sent(
        recipient=recipient
    )

    return True
