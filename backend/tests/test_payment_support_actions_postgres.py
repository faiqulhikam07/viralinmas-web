"""B06 disposable PostgreSQL row-lock and idempotency verification."""

import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.engine import make_url


if os.getenv("B06_POSTGRES_TEST") != "1":
    pytest.skip(
        "B06 PostgreSQL tests require B06_POSTGRES_TEST=1",
        allow_module_level=True,
    )

url = make_url(os.getenv("DATABASE_URL", ""))
expected_port = int(os.getenv("B06_POSTGRES_TEST_PORT", "55436"))
errors: list[str] = []
if os.getenv("APP_ENV") != "test":
    errors.append("APP_ENV must be exactly test")
if url.drivername != "postgresql+psycopg":
    errors.append("DATABASE_URL must use postgresql+psycopg")
if (url.host, url.port, url.database) != (
    "127.0.0.1",
    expected_port,
    "viralinmas_b06_test",
):
    errors.append(
        "DATABASE_URL identity must be "
        f"127.0.0.1:{expected_port}/viralinmas_b06_test"
    )
if errors:
    raise RuntimeError(
        "Unsafe B06 PostgreSQL test environment: " + "; ".join(errors)
    )


from app.db.session import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    AdminRole,
    AdminUser,
    AuditLog,
    PaymentSupportTicket,
    TelegramAction,
)
from app.schemas.payment_support import (  # noqa: E402
    PaymentSupportActionRequest,
    PaymentSupportReplyRequest,
)
from app.services.payment_support_service import (  # noqa: E402
    PaymentSupportConflictError,
    close_support_ticket,
    queue_support_reply,
)
from app.services.payment_support_worker_service import (  # noqa: E402
    claim_next_support_action,
)


OWNER_ID = 9906
TICKET_ID = 99061
USER_ID = 990601


def _cleanup(db):
    db.execute(delete(AuditLog).where(AuditLog.admin_user_id == OWNER_ID))
    db.execute(delete(TelegramAction).where(TelegramAction.user_id == USER_ID))
    db.execute(
        delete(PaymentSupportTicket).where(PaymentSupportTicket.id == TICKET_ID)
    )
    db.execute(delete(AdminUser).where(AdminUser.id == OWNER_ID))
    db.commit()


@pytest.fixture
def seeded():
    db = SessionLocal()
    _cleanup(db)
    db.add_all(
        [
            AdminUser(
                id=OWNER_ID,
                username="b06-pg-owner",
                password_hash="local-test-only",
                role=AdminRole.OWNER,
                is_active=True,
            ),
            PaymentSupportTicket(
                id=TICKET_ID,
                user_id=USER_ID,
                first_name="B06 PostgreSQL User",
                username=None,
                topic="B06 concurrency",
                message="Local disposable test.",
                status="open",
                created_at=__import__("datetime").datetime.now(
                    __import__("datetime").timezone.utc
                ),
                legacy_owner_message_refs=[],
            ),
        ]
    )
    db.commit()
    db.close()
    try:
        yield
    finally:
        cleanup = SessionLocal()
        try:
            _cleanup(cleanup)
        finally:
            cleanup.close()


def test_postgres_same_reply_request_creates_exactly_one_action(seeded):
    barrier = Barrier(2)

    def execute():
        db = SessionLocal()
        try:
            owner = db.get(AdminUser, OWNER_ID)
            barrier.wait()
            result = queue_support_reply(
                db,
                owner=owner,
                ticket_id=TICKET_ID,
                payload=PaymentSupportReplyRequest(
                    request_id="b06-pg-same-reply",
                    message="Balasan concurrency test.",
                ),
            )
            return result.replayed
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        replayed = list(pool.map(lambda _: execute(), range(2)))

    assert sorted(replayed) == [False, True]
    verify = SessionLocal()
    try:
        assert verify.scalar(
            select(func.count()).select_from(TelegramAction).where(
                TelegramAction.user_id == USER_ID
            )
        ) == 1
        assert verify.scalar(
            select(func.count()).select_from(AuditLog).where(
                AuditLog.admin_user_id == OWNER_ID,
                AuditLog.action == "payment.support.reply.queue",
            )
        ) == 1
    finally:
        verify.close()


def test_postgres_reply_vs_close_allows_only_one_active_action(seeded):
    barrier = Barrier(2)

    def reply():
        db = SessionLocal()
        try:
            owner = db.get(AdminUser, OWNER_ID)
            barrier.wait()
            queue_support_reply(
                db,
                owner=owner,
                ticket_id=TICKET_ID,
                payload=PaymentSupportReplyRequest(
                    request_id="b06-pg-race-reply",
                    message="Reply race.",
                ),
            )
            return "reply"
        except PaymentSupportConflictError:
            return "conflict"
        finally:
            db.close()

    def close():
        db = SessionLocal()
        try:
            owner = db.get(AdminUser, OWNER_ID)
            barrier.wait()
            close_support_ticket(
                db,
                owner=owner,
                ticket_id=TICKET_ID,
                payload=PaymentSupportActionRequest(
                    request_id="b06-pg-race-close"
                ),
            )
            return "close"
        except PaymentSupportConflictError:
            return "conflict"
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(reply), pool.submit(close)]
        outcomes = [future.result() for future in futures]

    assert outcomes.count("conflict") == 1
    assert len(set(outcomes) & {"reply", "close"}) == 1
    verify = SessionLocal()
    try:
        assert verify.scalar(
            select(func.count()).select_from(TelegramAction).where(
                TelegramAction.user_id == USER_ID,
                TelegramAction.status == "planned",
            )
        ) == 1
        ticket = verify.get(PaymentSupportTicket, TICKET_ID)
        assert ticket.status in {"open", "closed"}
    finally:
        verify.close()


def test_postgres_support_action_cannot_be_claimed_twice(seeded):
    setup = SessionLocal()
    try:
        result = queue_support_reply(
            setup,
            owner=setup.get(AdminUser, OWNER_ID),
            ticket_id=TICKET_ID,
            payload=PaymentSupportReplyRequest(
                request_id="b06-pg-claim-once",
                message="Claim exactly once.",
            ),
        )
        action = setup.get(TelegramAction, result.action.id)
        action.payload = {**action.payload, "execution_enabled": True}
        setup.commit()
    finally:
        setup.close()

    barrier = Barrier(2)

    def claim(worker_name):
        db = SessionLocal()
        try:
            barrier.wait()
            action = claim_next_support_action(db, worker_name=worker_name)
            action_id = None if action is None else action.id
            db.commit()
            return action_id
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        claimed = list(pool.map(claim, ("b06-worker-a", "b06-worker-b")))

    assert sum(value is not None for value in claimed) == 1
    verify = SessionLocal()
    try:
        action = verify.scalar(
            select(TelegramAction).where(TelegramAction.user_id == USER_ID)
        )
        assert action.status == "processing"
        assert action.attempt_count == 1
        assert action.locked_by in {"b06-worker-a", "b06-worker-b"}
    finally:
        verify.close()
