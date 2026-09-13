from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.models import (
    BotBlocklist,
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
    process_broadcast_recipient,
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


def test_blocklisted_after_plan_skipped_no_telegram(
    monkeypatch,
):
    """Blocklist mid-flight: recipient di-skip dan
    tidak ada Telegram call.

    Persistence lintas commit/reload dibuktikan pada
    tests/test_broadcast_b09b_postgres.py memakai
    PostgreSQL sungguhan.
    """
    engine = create_engine(
        "sqlite:///:memory:"
    )

    BroadcastJob.__table__.create(engine)
    BroadcastJobRecipient.__table__.create(engine)
    BotBlocklist.__table__.create(engine)

    db = Session(engine)

    job = make_job()
    recipient = make_recipient(
        recipient_id=1,
        user_id=101,
        status="planned",
    )

    db.add_all([job, recipient])
    db.commit()

    db.add(
        BotBlocklist(
            id=9001,
            user_id=101,
            reason="test block",
            is_blocked=True,
        )
    )
    db.commit()

    telegram_calls = []

    monkeypatch.setattr(
        "app.services.broadcast_worker_service"
        ".send_broadcast_snapshot",
        lambda **kwargs: (
            telegram_calls.append(kwargs)
            or {"ok": True, "message_id": 1}
        ),
    )

    claimed = claim_next_broadcast_recipient(
        db, job_id=job.id
    )
    assert claimed is not None
    assert claimed.status == "sending"

    result = process_broadcast_recipient(
        db=db,
        client=None,
        job=job,
        recipient=claimed,
        max_attempts=1,
        retry_base_seconds=1,
    )

    assert result is False
    assert claimed.status == "skipped"
    assert "BLOCKED_BEFORE_SEND" in (
        claimed.last_error
    )
    assert telegram_calls == []

    db.close()


def test_blocklist_skip_persists_after_commit_and_reload(
    monkeypatch,
):
    """plan -> block -> worker -> zero Telegram call
    -> recipient skipped -> skipped_count benar ->
    status/counter job akhir benar -> commit ->
    reload dari DB.

    Memakai SQLite file-backed engine sehingga reload
    benar-benar membaca ulang dari storage, bukan dari
    identity map session lama.
    """
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={
            "check_same_thread": False,
        },
        poolclass=StaticPool,
    )

    BroadcastJob.__table__.create(engine)
    BroadcastJobRecipient.__table__.create(engine)
    BotBlocklist.__table__.create(engine)

    db = Session(engine)

    job = make_job()
    job.target_count = 3
    job.status = "processing"
    job.started_at = datetime.now(
        timezone.utc
    )

    db.add(job)
    db.add_all(
        [
            make_recipient(
                recipient_id=1,
                user_id=201,
            ),
            make_recipient(
                recipient_id=2,
                user_id=202,
            ),
            make_recipient(
                recipient_id=3,
                user_id=203,
            ),
        ]
    )
    db.commit()

    # Blokir satu recipient SETELAH planning.
    db.add(
        BotBlocklist(
            id=9101,
            user_id=202,
            reason="blocked after planning",
            is_blocked=True,
        )
    )
    db.commit()

    telegram_calls = []

    monkeypatch.setattr(
        "app.services.broadcast_worker_service"
        ".send_broadcast_snapshot",
        lambda **kwargs: (
            telegram_calls.append(kwargs)
            or {"ok": True, "message_id": 1}
        ),
    )

    while True:
        claimed = (
            claim_next_broadcast_recipient(
                db, job_id=job.id
            )
        )

        if claimed is None:
            break

        process_broadcast_recipient(
            db=db,
            client=None,
            job=job,
            recipient=claimed,
            max_attempts=1,
            retry_base_seconds=0,
        )

    refresh_broadcast_job_counters(
        db, job=job
    )
    db.commit()

    # Zero Telegram call untuk user terblokir.
    called_ids = {
        call["user_id"]
        for call in telegram_calls
    }
    assert 202 not in called_ids
    assert called_ids == {201, 203}

    job_id = job.id
    db.close()

    # Reload dari DB lewat session baru.
    verify = Session(engine)
    try:
        stored = verify.get(
            BroadcastJob, job_id
        )

        assert stored is not None
        assert stored.skipped_count == 1
        assert stored.sent_count == 2
        assert stored.failed_count == 0
        assert stored.status == "completed"
        assert (
            stored.completed_at is not None
        )

        blocked = verify.scalar(
            select(
                BroadcastJobRecipient
            ).where(
                BroadcastJobRecipient.job_id
                == job_id,
                BroadcastJobRecipient.user_id
                == 202,
            )
        )

        assert blocked is not None
        assert blocked.status == "skipped"
        assert (
            "BLOCKED_BEFORE_SEND"
            in blocked.last_error
        )
        assert blocked.sent_at is None

        sent = sorted(
            row.user_id
            for row in verify.scalars(
                select(
                    BroadcastJobRecipient
                ).where(
                    BroadcastJobRecipient
                    .job_id
                    == job_id,
                    BroadcastJobRecipient
                    .status
                    == "sent",
                )
            ).all()
        )

        assert sent == [201, 203]

    finally:
        verify.close()


def test_blocklist_rechecked_before_retry_send(
    monkeypatch,
):
    """Blocker B09B #4: blocklist live dicek ulang
    SEBELUM setiap attempt Telegram.

    Skenario:

    attempt 1 -> belum diblokir -> Telegram 429
    -> backoff (sleep di-inject, tidak tidur nyata)
    -> owner memblokir recipient dari session lain
    -> sebelum attempt 2 blocklist dicek ulang
    -> recipient sudah diblokir
    -> TIDAK ada panggilan Telegram kedua
    -> recipient dipersist sebagai skipped
    -> sent_at tetap NULL
    -> counters/job final state benar.

    Tanpa perbaikan ini, attempt 2 tetap mengirim
    walaupun recipient sudah diblokir saat backoff.
    """
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={
            "check_same_thread": False,
        },
        poolclass=StaticPool,
    )

    BroadcastJob.__table__.create(engine)
    BroadcastJobRecipient.__table__.create(engine)
    BotBlocklist.__table__.create(engine)

    db = Session(engine)

    job = make_job()
    job.target_count = 1
    job.status = "processing"
    job.started_at = datetime.now(
        timezone.utc
    )

    recipient = make_recipient(
        recipient_id=1,
        user_id=401,
        status="planned",
    )

    db.add_all([job, recipient])
    db.commit()

    claimed = claim_next_broadcast_recipient(
        db, job_id=job.id
    )
    assert claimed is not None
    assert claimed.status == "sending"

    telegram_calls = []
    sleeps = []
    committed_during_backoff = {"done": False}

    def _fake_send(**kwargs):
        telegram_calls.append(kwargs)

        if len(telegram_calls) == 1:
            # Attempt #1: Telegram rate limit.
            raise TelegramApiError(
                "rate",
                error_code=429,
                retry_after=5,
            )

        # Attempt #2 seharusnya tidak pernah terjadi.
        return {
            "ok": True,
            "message_id": 1,
        }

    def _fake_sleep(seconds):
        # Backoff TIDAK menidurkan test. Justru di
        # sinilah owner memblokir recipient dari
        # "session lain", lalu commit, sehingga
        # blocklist yang terlihat oleh worker benar-
        # benar berubah di storage.
        sleeps.append(seconds)

        if not committed_during_backoff["done"]:
            blocked = Session(engine)
            try:
                blocked.add(
                    BotBlocklist(
                        id=9201,
                        user_id=401,
                        reason=(
                            "blocked during backoff"
                        ),
                        is_blocked=True,
                    )
                )
                blocked.commit()
            finally:
                blocked.close()

            committed_during_backoff["done"] = (
                True
            )

    monkeypatch.setattr(
        "app.services.broadcast_worker_service"
        ".send_broadcast_snapshot",
        _fake_send,
    )

    monkeypatch.setattr(
        broadcast_worker_service.time,
        "sleep",
        _fake_sleep,
    )

    result = process_broadcast_recipient(
        db=db,
        client=None,
        job=job,
        recipient=claimed,
        max_attempts=3,
        retry_base_seconds=1,
    )

    # ---- retry dibatalkan, bukan sukses ----
    assert result is False

    # ---- Telegram dipanggil TEPAT SATU kali ----
    assert len(telegram_calls) == 1
    assert (
        telegram_calls[0]["user_id"] == 401
    )

    # ---- backoff attempt #1 benar-benar terjadi ----
    assert sleeps == [5]

    # ---- block dikomit selama backoff ----
    assert (
        committed_during_backoff["done"]
        is True
    )

    # ---- recipient dipersist skipped ----
    assert claimed.status == "skipped"
    assert (
        "BLOCKED_BEFORE_RETRY"
        in claimed.last_error
    )
    assert claimed.sent_at is None

    refresh_broadcast_job_counters(
        db, job=job
    )
    db.commit()

    # ---- counters / job final state ----
    assert job.sent_count == 0
    assert job.failed_count == 0
    assert job.skipped_count == 1
    assert job.status == "completed"
    assert job.completed_at is not None

    job_id = job.id
    db.close()

    # ---- reload dari storage ----
    verify = Session(engine)
    try:
        stored_job = verify.get(
            BroadcastJob, job_id
        )
        assert stored_job is not None
        assert stored_job.sent_count == 0
        assert stored_job.failed_count == 0
        assert stored_job.skipped_count == 1
        assert stored_job.status == "completed"

        stored_recipient = verify.get(
            BroadcastJobRecipient, 1
        )
        assert stored_recipient is not None
        assert (
            stored_recipient.status
            == "skipped"
        )
        assert (
            stored_recipient.sent_at
            is None
        )
    finally:
        verify.close()


def test_send_with_retry_gate_stops_before_next_attempt(
    monkeypatch,
):
    """Hook ``before_attempt`` dijalankan sebelum
    SETIAP kirim dan dapat menghentikan retry tanpa
    memanggil sender lagi."""
    from app.services.broadcast_worker_service import (
        RecipientBlockedDuringRetryError,
    )

    calls = []
    gate_calls = []
    sleeps = []

    monkeypatch.setattr(
        broadcast_worker_service.time,
        "sleep",
        lambda seconds: sleeps.append(seconds),
    )

    def sender():
        calls.append(True)

        raise TelegramApiError(
            "rate",
            error_code=429,
            retry_after=2,
        )

    def gate():
        gate_calls.append(True)

        if len(gate_calls) >= 2:
            raise RecipientBlockedDuringRetryError(
                "blocked"
            )

    with pytest.raises(
        RecipientBlockedDuringRetryError
    ):
        send_with_retry(
            send_once=sender,
            max_attempts=5,
            retry_base_seconds=1,
            before_attempt=gate,
        )

    # Satu kirim, satu backoff, gate menolak attempt 2.
    assert len(calls) == 1
    assert len(gate_calls) == 2
    assert sleeps == [2]


def test_send_with_retry_without_gate_unchanged(
    monkeypatch,
):
    """Tanpa hook, semantik retry lama tetap sama."""
    calls = []
    sleeps = []

    monkeypatch.setattr(
        broadcast_worker_service.time,
        "sleep",
        lambda seconds: sleeps.append(seconds),
    )

    def sender():
        calls.append(True)

        if len(calls) == 1:
            raise TelegramApiError(
                "rate",
                error_code=429,
                retry_after=3,
            )

        return {"ok": True}

    result = send_with_retry(
        send_once=sender,
        max_attempts=3,
        retry_base_seconds=2,
        before_attempt=None,
    )

    assert result == {"ok": True}
    assert len(calls) == 2
    assert sleeps == [3]
