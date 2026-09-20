import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from fastapi import HTTPException
from sqlalchemy import BigInteger, create_engine, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from sqlalchemy.exc import IntegrityError

from app.auth.rbac import require_owner
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminRole,
    AdminUser,
    AuditLog,
    BroadcastJob,
    BroadcastJobRecipient,
    BroadcastMediaType,
    BroadcastTemplate,
    PaymentChannel,
    PaymentChannelPurpose,
    PaymentChannelStatus,
    TelegramChannelAccessType,
    VipPackage,
)
from app.schemas.broadcast_jobs import BroadcastJobPlanRequest
from app.services import broadcast_jobs_service, broadcast_worker_service
from app.services.broadcast_chat_targets_service import (
    discover_broadcast_chat_targets,
    evaluate_broadcast_chat_eligibility,
)
from app.services.broadcast_jobs_service import (
    BroadcastChatTargetsInvalidError,
    BroadcastIdempotencyConflictError,
    create_broadcast_job,
    dispatch_broadcast_job,
)
from app.services.broadcast_sender_service import BroadcastSendResult
from app.services.broadcast_worker_service import process_broadcast_recipient
from app.services.telegram_api_client import TelegramApiError


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(type_, compiler, **kw):
    return "JSON"


@compiles(BigInteger, "sqlite")
def _compile_bigint_sqlite(type_, compiler, **kw):
    return "INTEGER"


def make_session() -> Session:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    for table in (
        AdminUser.__table__,
        AuditLog.__table__,
        BroadcastTemplate.__table__,
        PaymentChannel.__table__,
        VipPackage.__table__,
        BroadcastJob.__table__,
        BroadcastJobRecipient.__table__,
    ):
        table.create(engine)
    return Session(engine)


def seed_owner_template(db: Session) -> AdminUser:
    owner = AdminUser(
        id=1,
        username="owner-pay023",
        password_hash="test",
        role=AdminRole.OWNER,
        is_active=True,
    )
    template = BroadcastTemplate(
        id=8,
        name="Channel Notice",
        media_type=BroadcastMediaType.TEXT,
        file_id=None,
        caption="Hello channel",
        button_text=None,
        button_url=None,
        legacy_created_by=1,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add_all([owner, template])
    db.commit()
    return owner


def add_channel(
    db: Session,
    *,
    row_id: int,
    chat_id: int | None,
    username: str | None = None,
    status: PaymentChannelStatus = PaymentChannelStatus.ACTIVE,
) -> None:
    db.add(
        PaymentChannel(
            id=row_id,
            name=f"Target {row_id}",
            purpose=PaymentChannelPurpose.CONNECTED,
            access_type=(
                TelegramChannelAccessType.PUBLIC
                if username
                else TelegramChannelAccessType.PRIVATE
            ),
            chat_id=chat_id,
            username=username,
            link=None,
            status=status,
        )
    )
    db.commit()


class FakeTelegram:
    def __init__(self, chats, members):
        self.chats = chats
        self.members = members
        self.get_chat_calls = []
        self.member_calls = 0
        self.send_calls = []

    def get_me(self):
        return {"id": 777, "is_bot": True}

    def get_chat(self, *, chat_id):
        self.get_chat_calls.append(chat_id)
        value = self.chats.get(chat_id)
        if isinstance(value, Exception):
            raise value
        if value is None:
            raise TelegramApiError("not found", error_code=400)
        return dict(value)

    def get_chat_member(self, *, chat_id, user_id):
        assert user_id == 777
        self.member_calls += 1
        value = self.members[chat_id]
        if isinstance(value, list):
            value = value.pop(0)
        if isinstance(value, Exception):
            raise value
        return dict(value)

    def send_message(self, *, chat_id, text, reply_markup=None):
        self.send_calls.append((chat_id, text, reply_markup))
        return {"message_id": 1}


def green_member(**overrides):
    value = {
        "status": "administrator",
        "can_invite_users": True,
        "can_promote_members": True,
        "can_post_messages": True,
    }
    value.update(overrides)
    return value


def plan_payload(chat_ids, *, key="pay023-key-a"):
    return BroadcastJobPlanRequest(
        template_id=8,
        audience="channel_group",
        chat_ids=chat_ids,
        reason="Channel campaign",
        idempotency_key=key,
        confirmation="PLAN",
    )


@pytest.mark.parametrize(
    ("change", "reason_code"),
    [
        ({"reachable": False}, "unreachable"),
        ({"chat_type": "private"}, "unsupported_chat_type"),
        ({"bot_is_admin": False}, "bot_not_admin"),
        ({"can_invite_users": False}, "missing_invite_permission"),
        ({"can_promote_members": False}, "missing_promote_permission"),
    ],
)
def test_canonical_strict_green_rejections(change, reason_code):
    snapshot = {
        "chat_id": -1001,
        "reachable": True,
        "chat_type": "supergroup",
        "bot_status": "administrator",
        "bot_is_admin": True,
        "can_invite_users": True,
        "can_promote_members": True,
        "can_post_messages": True,
    }
    snapshot.update(change)
    eligible, code, _ = evaluate_broadcast_chat_eligibility(snapshot)
    assert eligible is False
    assert code == reason_code


def test_channel_requires_post_unless_creator():
    snapshot = {
        "chat_id": -1002,
        "reachable": True,
        "chat_type": "channel",
        "bot_status": "administrator",
        "bot_is_admin": True,
        "can_invite_users": True,
        "can_promote_members": True,
        "can_post_messages": False,
    }
    assert evaluate_broadcast_chat_eligibility(snapshot)[1] == "channel_post_forbidden"
    snapshot["bot_status"] = "creator"
    assert evaluate_broadcast_chat_eligibility(snapshot)[0] is True
    snapshot["classification"] = "legacy_vip"
    assert evaluate_broadcast_chat_eligibility(snapshot)[0] is True
    for chat_type in ("group", "supergroup"):
        snapshot.update(
            chat_type=chat_type,
            bot_status="administrator",
            can_post_messages=False,
        )
        assert evaluate_broadcast_chat_eligibility(snapshot)[0] is True
    snapshot["chat_id"] = 0
    assert evaluate_broadcast_chat_eligibility(snapshot)[1] == "invalid_chat_id"


def test_discovery_deduplicates_sources_and_excludes_inactive():
    db = make_session()
    add_channel(db, row_id=1, chat_id=-1001)
    add_channel(
        db,
        row_id=2,
        chat_id=-1002,
        status=PaymentChannelStatus.INACTIVE,
    )
    db.add(VipPackage(id=5, nama="VIP", group_id=-1001, link=None, is_visible=0))
    db.commit()
    client = FakeTelegram(
        {-1001: {"id": -1001, "type": "supergroup", "title": "VIP"}},
        {-1001: green_member()},
    )
    rows = discover_broadcast_chat_targets(db=db, client=client)
    assert len(rows) == 1
    assert rows[0]["eligible"] is True
    assert {source["type"] for source in rows[0]["sources"]} == {
        "payment_channel",
        "vip_package",
    }
    assert -1002 not in client.get_chat_calls
    db.close()


def test_discovery_resolves_username_to_stable_chat_id():
    db = make_session()
    add_channel(db, row_id=1, chat_id=None, username="vip_public")
    client = FakeTelegram(
        {"@vip_public": {"id": -1003, "type": "channel", "title": "Public"}},
        {-1003: green_member()},
    )
    rows = discover_broadcast_chat_targets(db=db, client=client)
    assert rows[0]["chat_id"] == -1003
    assert rows[0]["eligible"] is True
    db.close()


def test_planning_is_atomic_and_snapshots_chat_target():
    db = make_session()
    owner = seed_owner_template(db)
    add_channel(db, row_id=1, chat_id=-1001)
    client = FakeTelegram(
        {-1001: {"id": -1001, "type": "supergroup", "title": "VIP"}},
        {-1001: green_member()},
    )
    job, created = create_broadcast_job(
        db=db,
        owner=owner,
        payload=plan_payload([-1001]),
        telegram_client=client,
    )
    recipient = db.scalar(select(BroadcastJobRecipient))
    assert created is True
    assert job.target_count == 1
    assert job.target_fingerprint is not None
    assert recipient.target_type == "chat"
    assert recipient.user_id is None
    assert recipient.chat_id == -1001
    assert recipient.target_snapshot["title"] == "VIP"
    assert client.send_calls == []
    db.close()


def test_planning_rejects_mixed_eligibility_without_partial_rows():
    db = make_session()
    owner = seed_owner_template(db)
    add_channel(db, row_id=1, chat_id=-1001)
    add_channel(db, row_id=2, chat_id=-1002)
    client = FakeTelegram(
        {
            -1001: {"id": -1001, "type": "supergroup", "title": "Good"},
            -1002: {"id": -1002, "type": "channel", "title": "Bad"},
        },
        {
            -1001: green_member(),
            -1002: green_member(can_post_messages=False),
        },
    )
    with pytest.raises(BroadcastChatTargetsInvalidError) as caught:
        create_broadcast_job(
            db=db,
            owner=owner,
            payload=plan_payload([-1002, -1001]),
            telegram_client=client,
        )
    assert caught.value.invalid_targets[0]["reason_code"] == "channel_post_forbidden"
    assert db.scalar(select(func.count()).select_from(BroadcastJob)) == 0
    assert db.scalar(select(func.count()).select_from(BroadcastJobRecipient)) == 0
    db.close()


def test_idempotency_uses_sorted_deduplicated_target_set():
    db = make_session()
    owner = seed_owner_template(db)
    add_channel(db, row_id=1, chat_id=-1001)
    add_channel(db, row_id=2, chat_id=-1002)
    client = FakeTelegram(
        {
            -1001: {"id": -1001, "type": "supergroup", "title": "A"},
            -1002: {"id": -1002, "type": "supergroup", "title": "B"},
        },
        {-1001: green_member(), -1002: green_member()},
    )
    first, _ = create_broadcast_job(
        db=db,
        owner=owner,
        payload=plan_payload([-1001, -1002, -1001]),
        telegram_client=client,
    )
    calls = len(client.get_chat_calls)
    replay, created = create_broadcast_job(
        db=db,
        owner=owner,
        payload=plan_payload([-1002, -1001]),
        telegram_client=client,
    )
    assert replay.id == first.id
    assert created is False
    assert len(client.get_chat_calls) == calls
    with pytest.raises(BroadcastIdempotencyConflictError):
        create_broadcast_job(
            db=db,
            owner=owner,
            payload=plan_payload([-1001]),
            telegram_client=client,
        )
    db.close()


def test_worker_revalidates_before_retry_and_skips_after_permission_loss(monkeypatch):
    db = make_session()
    recipient = BroadcastJobRecipient(
        id=1,
        job_id=1,
        target_type="chat",
        user_id=None,
        chat_id=-1001,
        target_snapshot={"title": "VIP", "sources": []},
        status="planned",
    )
    job = BroadcastJob(
        id=1,
        idempotency_key="worker-chat-key",
        template_id=1,
        audience="channel_group",
        target_fingerprint="a" * 64,
        status="processing",
        template_name="T",
        media_type="text",
        caption="Hello",
        target_count=1,
        sent_count=0,
        failed_count=0,
        skipped_count=0,
        reason="worker",
    )
    client = FakeTelegram(
        {-1001: {"id": -1001, "type": "supergroup", "title": "VIP"}},
        {
            -1001: [
                green_member(),
                green_member(can_promote_members=False),
            ]
        },
    )
    sends = []

    def rate_limited(**kwargs):
        sends.append(kwargs["chat_id"])
        raise TelegramApiError("rate", error_code=429, retry_after=0.001)

    monkeypatch.setattr(broadcast_worker_service, "send_broadcast_snapshot", rate_limited)
    monkeypatch.setattr(broadcast_worker_service.time, "sleep", lambda _: None)
    delivered = process_broadcast_recipient(
        db=db,
        client=client,
        job=job,
        recipient=recipient,
        max_attempts=3,
        retry_base_seconds=0.001,
    )
    assert delivered is False
    assert sends == [-1001]
    assert client.member_calls == 2
    assert recipient.status == "skipped"
    assert "missing_promote_permission" in recipient.last_error
    db.close()


def test_worker_eligible_chat_uses_existing_sender(monkeypatch):
    db = make_session()
    recipient = BroadcastJobRecipient(
        target_type="chat",
        user_id=None,
        chat_id=-1001,
        target_snapshot={"title": "VIP", "sources": []},
        status="planned",
    )
    job = BroadcastJob(
        media_type="text",
        file_id=None,
        caption="Hello",
        button_text=None,
        button_url=None,
    )
    client = FakeTelegram(
        {-1001: {"id": -1001, "type": "supergroup", "title": "VIP"}},
        {-1001: green_member()},
    )
    destinations = []

    def successful(**kwargs):
        destinations.append(kwargs["chat_id"])
        return BroadcastSendResult(
            success=True,
            user_id=kwargs["chat_id"],
            media_type="text",
            telegram_api_called=True,
            message_id=1,
        )

    monkeypatch.setattr(broadcast_worker_service, "send_broadcast_snapshot", successful)
    assert process_broadcast_recipient(
        db=db,
        client=client,
        job=job,
        recipient=recipient,
        max_attempts=1,
        retry_base_seconds=0,
    ) is True
    assert destinations == [-1001]
    assert recipient.status == "sent"

    ineligible_members = [
        green_member(status="member"),
        green_member(can_invite_users=False),
        green_member(can_promote_members=False),
        green_member(can_post_messages=False),
        TelegramApiError("unreachable", error_code=400),
    ]
    for offset, member in enumerate(ineligible_members, start=1):
        candidate = BroadcastJobRecipient(
            target_type="chat",
            user_id=None,
            chat_id=-2000 - offset,
            target_snapshot={"title": "Lost", "sources": []},
            status="planned",
        )
        chat_type = "channel" if offset == 4 else "supergroup"
        failing_client = FakeTelegram(
            {
                candidate.chat_id: (
                    TelegramApiError("unreachable", error_code=400)
                    if offset == 5
                    else {"id": candidate.chat_id, "type": chat_type, "title": "Lost"}
                )
            },
            {candidate.chat_id: member},
        )
        assert process_broadcast_recipient(
            db=db,
            client=failing_client,
            job=job,
            recipient=candidate,
            max_attempts=1,
            retry_base_seconds=0,
        ) is False
        assert candidate.status == "skipped"
    assert destinations == [-1001]
    db.close()


def test_historical_legacy_dispatch_replay_remains_safe():
    db = make_session()
    owner = seed_owner_template(db)
    requested_at = datetime.now(timezone.utc)
    job = BroadcastJob(
        id=9,
        idempotency_key="legacy-requested",
        template_id=8,
        audience="package",
        audience_package_id=5,
        status="planned",
        template_name="Legacy",
        media_type="text",
        caption="Legacy",
        target_count=0,
        sent_count=0,
        failed_count=0,
        skipped_count=0,
        reason="legacy",
        execution_requested_at=requested_at,
        execution_requested_by=1,
    )
    db.add(job)
    db.commit()
    row, dispatched = dispatch_broadcast_job(
        db=db,
        owner=owner,
        job=job,
        reason="replay",
    )
    assert dispatched is False
    assert row.execution_requested_at.replace(tzinfo=timezone.utc) == requested_at
    db.close()


def test_discovery_api_owner_only_and_never_sends(monkeypatch):
    db = make_session()
    owner = seed_owner_template(db)
    add_channel(db, row_id=1, chat_id=-1001)
    client = FakeTelegram(
        {-1001: {"id": -1001, "type": "supergroup", "title": "VIP"}},
        {-1001: green_member()},
    )
    monkeypatch.setattr(
        "app.api.v1.broadcast_jobs.get_payment_telegram_client",
        lambda: client,
    )
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[require_owner] = lambda: owner
    try:
        response = TestClient(app).get("/api/v1/payment/broadcast/jobs/chat-targets")
        assert response.status_code == 200
        assert response.json()["data"][0]["eligible"] is True
        assert client.send_calls == []
    finally:
        app.dependency_overrides.clear()
        db.close()


def test_admin_is_denied_by_owner_guard():
    admin = AdminUser(
        id=2,
        username="admin-pay023",
        password_hash="test",
        role=AdminRole.ADMIN,
        is_active=True,
    )
    with pytest.raises(HTTPException) as caught:
        require_owner(admin)
    assert caught.value.status_code == 403


@pytest.mark.parametrize(
    ("values", "valid"),
    [
        ({"target_type": "user", "user_id": 10, "chat_id": None}, True),
        ({"target_type": "chat", "user_id": None, "chat_id": -1001}, True),
        ({"target_type": "user", "user_id": 10, "chat_id": -1001}, False),
        ({"target_type": "chat", "user_id": None, "chat_id": None}, False),
    ],
)
def test_recipient_exactly_one_target_storage_invariant(values, valid):
    db = make_session()
    job = BroadcastJob(
        id=1,
        idempotency_key="invariant-job",
        template_id=1,
        audience="all_users",
        status="planned",
        template_name="T",
        media_type="text",
        caption="T",
        target_count=1,
        sent_count=0,
        failed_count=0,
        skipped_count=0,
        reason="test",
    )
    db.add(job)
    db.flush()
    db.add(BroadcastJobRecipient(job_id=1, status="planned", **values))
    if valid:
        db.flush()
    else:
        with pytest.raises(IntegrityError):
            db.flush()
    db.rollback()
    db.close()


def test_duplicate_chat_recipient_is_rejected_per_job():
    db = make_session()
    db.add(
        BroadcastJob(
            id=1,
            idempotency_key="duplicate-job",
            template_id=1,
            audience="channel_group",
            target_fingerprint="b" * 64,
            status="planned",
            template_name="T",
            media_type="text",
            caption="T",
            target_count=2,
            sent_count=0,
            failed_count=0,
            skipped_count=0,
            reason="test",
        )
    )
    db.flush()
    db.add_all([
        BroadcastJobRecipient(
            job_id=1,
            target_type="chat",
            chat_id=-1001,
            user_id=None,
            status="planned",
        ),
        BroadcastJobRecipient(
            job_id=1,
            target_type="chat",
            chat_id=-1001,
            user_id=None,
            status="planned",
        ),
    ])
    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()
    db.close()
