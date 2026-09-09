from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.models import (
    BroadcastJob,
    BroadcastJobRecipient,
)
from app.services import (
    broadcast_worker_service,
)
from app.services.broadcast_worker_service import (
    calculate_retry_delay,
    claim_next_broadcast_job,
    claim_next_broadcast_recipient,
    is_retryable_telegram_error,
    mark_broadcast_recipient_failed,
    mark_broadcast_recipient_sent,
    recover_stuck_broadcast_recipients,
    refresh_broadcast_job_counters,
    send_with_retry,
)
from app.services.telegram_api_client import (
    TelegramApiError,
)


def make_db():
    engine = create_engine(
        "sqlite:///:memory:"
    )

    BroadcastJob.__table__.create(
        engine
    )

    BroadcastJobRecipient.__table__.create(
        engine
    )

    return Session(
        engine
    )


def make_job(
    *,
    job_id=1,
):
    return BroadcastJob(
        id=job_id,
        idempotency_key=(
            f"broadcast-job-{job_id}"
        ),
        template_id=1,
        audience="all_users",
        status="planned",
        template_name="Test",
        media_type="text",
        file_id=None,
        caption="Hello",
        button_text=None,
        button_url=None,
        target_count=2,
        sent_count=0,
        failed_count=0,
        skipped_count=0,
        created_by=1,
        reason="test worker",
        execution_requested_by=1,
        execution_requested_at=datetime.now(timezone.utc),
    )


def make_recipient(
    *,
    recipient_id,
    job_id=1,
    user_id=100,
    status="planned",
):
    return BroadcastJobRecipient(
        id=recipient_id,
        job_id=job_id,
        user_id=user_id,
        status=status,
    )


def test_retryable_error_policy():
    assert (
        is_retryable_telegram_error(
            TelegramApiError(
                "network"
            )
        )
        is False
    )

    assert (
        is_retryable_telegram_error(
            TelegramApiError(
                "rate",
                error_code=429,
            )
        )
        is True
    )

    assert (
        is_retryable_telegram_error(
            TelegramApiError(
                "server",
                error_code=502,
            )
        )
        is False
    )

    assert (
        is_retryable_telegram_error(
            TelegramApiError(
                "forbidden",
                error_code=403,
            )
        )
        is False
    )


def test_retry_after_wins():
    exc = TelegramApiError(
        "rate",
        error_code=429,
        retry_after=7,
    )

    assert calculate_retry_delay(
        exc=exc,
        attempt=1,
        base_seconds=2,
    ) == 7


def test_send_with_retry_succeeds(
    monkeypatch,
):
    calls = []
    sleeps = []

    monkeypatch.setattr(
        broadcast_worker_service.time,
        "sleep",
        lambda seconds: (
            sleeps.append(seconds)
        ),
    )

    def sender():
        calls.append(
            True
        )

        if len(calls) == 1:
            raise TelegramApiError(
                "rate",
                error_code=429,
                retry_after=3,
            )

        return {
            "ok": True
        }

    result = send_with_retry(
        send_once=sender,
        max_attempts=3,
        retry_base_seconds=2,
    )

    assert result == {
        "ok": True
    }

    assert len(calls) == 2
    assert sleeps == [3]


def test_non_retryable_error_stops():
    calls = []

    def sender():
        calls.append(
            True
        )

        raise TelegramApiError(
            "forbidden",
            error_code=403,
        )

    with pytest.raises(
        TelegramApiError
    ):
        send_with_retry(
            send_once=sender,
            max_attempts=3,
            retry_base_seconds=1,
        )

    assert len(calls) == 1


def test_claim_job_and_recipient():
    db = make_db()

    job = make_job()

    db.add(job)

    db.add(
        make_recipient(
            recipient_id=10,
            user_id=101,
        )
    )

    db.commit()

    claimed_job = (
        claim_next_broadcast_job(
            db
        )
    )

    assert claimed_job is not None
    assert (
        claimed_job.status
        == "processing"
    )

    claimed_recipient = (
        claim_next_broadcast_recipient(
            db,
            job_id=1,
        )
    )

    assert (
        claimed_recipient
        is not None
    )

    assert (
        claimed_recipient.status
        == "sending"
    )

    db.close()


def test_mark_sent_and_complete():
    db = make_db()

    job = make_job()

    recipient_a = make_recipient(
        recipient_id=1,
        user_id=101,
        status="sending",
    )

    recipient_b = make_recipient(
        recipient_id=2,
        user_id=102,
        status="sent",
    )

    db.add_all(
        [
            job,
            recipient_a,
            recipient_b,
        ]
    )

    db.commit()

    mark_broadcast_recipient_sent(
        recipient=recipient_a
    )

    refresh_broadcast_job_counters(
        db,
        job=job,
    )

    db.commit()

    assert job.sent_count == 2
    assert job.failed_count == 0
    assert job.status == "completed"
    assert job.completed_at is not None

    db.close()


def test_failed_recipient_marks_job_failed():
    db = make_db()

    job = make_job()

    recipient = make_recipient(
        recipient_id=1,
        user_id=101,
        status="sending",
    )

    db.add_all(
        [
            job,
            recipient,
        ]
    )

    db.commit()

    mark_broadcast_recipient_failed(
        recipient=recipient,
        error=RuntimeError(
            "Telegram rejected"
        ),
    )

    refresh_broadcast_job_counters(
        db,
        job=job,
    )

    db.commit()

    assert (
        recipient.status
        == "failed"
    )

    assert job.failed_count == 1
    assert job.status == "failed"

    db.close()


def test_recover_stuck_sending():
    db = make_db()

    db.add(
        make_job()
    )

    db.add(
        make_recipient(
            recipient_id=1,
            status="sending",
        )
    )

    db.commit()

    total = (
        recover_stuck_broadcast_recipients(
            db
        )
    )

    db.commit()

    recipient = db.get(
        BroadcastJobRecipient,
        1,
    )

    assert total == 1
    assert recipient.status == "failed"
    assert (
        "UNCERTAIN_DELIVERY"
        in recipient.last_error
    )

    db.close()
