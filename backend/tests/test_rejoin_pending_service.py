from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from app.models import AdminRole, AdminUser, AuditLog
from app.schemas.rejoin_pending import (
    RejoinPendingApproveRequest,
    RejoinPendingRejectRequest,
)
from app.services import rejoin_pending_service as service


OWNER_ID = 7
USER_ID = 1001
PACKAGE_ID = 50
GROUP_ID = -100999


def owner():
    return AdminUser(
        id=OWNER_ID,
        username="owner",
        password_hash="x",
        role=AdminRole.OWNER,
        is_active=True,
    )


def pending_record(**overrides):
    values = {
        "user_id": USER_ID,
        "data": {
            "package_id": PACKAGE_ID,
            "status": "pending",
            "reason": "mau balik",
            "requested_at": "2026-09-10T10:00:00Z",
        },
        "created_at": datetime(2026, 9, 10, tzinfo=timezone.utc),
        "updated_at": datetime(2026, 9, 10, tzinfo=timezone.utc),
    }
    values.update(overrides)
    data = values.pop("data")
    record = SimpleNamespace(**values, data=data)
    return record


def approved_record(**overrides):
    values = {
        "user_id": USER_ID,
        "data": {
            "package_id": PACKAGE_ID,
            "status": "approved",
            "reason": "mau balik",
            "requested_at": "2026-09-10T10:00:00Z",
            "approved_at": "2026-09-11T12:00:00Z",
            "approved_by": OWNER_ID,
        },
        "created_at": datetime(2026, 9, 10, tzinfo=timezone.utc),
        "updated_at": datetime(2026, 9, 11, tzinfo=timezone.utc),
    }
    values.update(overrides)
    data = values.pop("data")
    record = SimpleNamespace(**values, data=data)
    return record


def fake_package(**overrides):
    values = {
        "id": PACKAGE_ID,
        "nama": "VIP Gold",
        "group_id": GROUP_ID,
        "link": None,
        "is_visible": 1,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def fake_entitlement(**overrides):
    values = {
        "user_id": USER_ID,
        "package_id": PACKAGE_ID,
        "status": "active",
        "expires_at": None,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


class FakeDb:
    def __init__(self, *, scalars_results=None, scalar_results=None, get_results=None):
        self.added = []
        self.commits = 0
        self.refreshes = 0
        self.rollbacks = 0
        self._scalars_results = list(scalars_results or [])
        self._scalar_results = list(scalar_results or [])
        self._get_results = list(get_results or [])
        self._scalar_call_count = 0
        self._scalars_call_count = 0
        self._get_call_count = 0
        self._next_id = 1000

    def add(self, row):
        self.added.append(row)

    def commit(self):
        self.commits += 1

    def refresh(self, row):
        self.refreshes += 1

    def rollback(self):
        self.rollbacks += 1

    def scalar(self, query):
        if self._scalar_call_count < len(self._scalar_results):
            result = self._scalar_results[self._scalar_call_count]
            self._scalar_call_count += 1
            return result
        return None

    def scalars(self, query):
        if self._scalars_call_count < len(self._scalars_results):
            result = self._scalars_results[self._scalars_call_count]
            self._scalars_call_count += 1
            return result
        return Mock(all=lambda: [])

    def get(self, model, id_):
        if self._get_call_count < len(self._get_results):
            result = self._get_results[self._get_call_count]
            self._get_call_count += 1
            return result
        return None

    def flush(self):
        for row in self.added:
            if getattr(row, "id", None) is None:
                row.id = self._next_id
                self._next_id += 1


class TestParseData:
    def test_parses_full_data(self):
        data = {
            "package_id": 10,
            "status": "pending",
            "reason": "test",
            "requested_at": "2026-09-10T10:00:00Z",
        }
        result = service._parse_data(data)
        assert result["package_id"] == 10
        assert result["status"] == "pending"
        assert result["reason"] == "test"
        assert result["requested_at"] == "2026-09-10T10:00:00Z"

    def test_defaults_missing_fields(self):
        result = service._parse_data({})
        assert result["package_id"] is None
        assert result["status"] == "pending"
        assert result["reason"] is None
        assert result["requested_at"] is None


class TestValidatePersonalInviteShape:
    def test_valid_telegram_link(self):
        invite = SimpleNamespace(invite_link="https://t.me/+ABC123")
        assert service._validate_personal_invite_shape(invite) is True

    def test_empty_link(self):
        invite = SimpleNamespace(invite_link="")
        assert service._validate_personal_invite_shape(invite) is False

    def test_none_link(self):
        invite = SimpleNamespace(invite_link=None)
        assert service._validate_personal_invite_shape(invite) is False

    def test_non_telegram_link(self):
        invite = SimpleNamespace(invite_link="https://example.com/invite")
        assert service._validate_personal_invite_shape(invite) is False

    def test_whitespace_link(self):
        invite = SimpleNamespace(invite_link="  ")
        assert service._validate_personal_invite_shape(invite) is False


class TestBuildDetailContext:
    def test_pending_no_package(self):
        record = pending_record(data={
            "package_id": None,
            "status": "pending",
        })
        db = FakeDb(
            scalar_results=[None, None],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["can_approve"] is False
        assert ctx["can_reject"] is True
        assert any("Package tidak ditemukan" in b for b in ctx["blockers"])

    def test_pending_package_missing(self):
        record = pending_record()
        db = FakeDb(
            scalar_results=[None, None],
            get_results=[None],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["can_approve"] is False
        assert any("Package tidak ditemukan" in b for b in ctx["blockers"])

    def test_pending_blocked_user(self):
        record = pending_record()
        entitlement = fake_entitlement()
        blocked = SimpleNamespace(user_id=USER_ID, is_blocked=True)
        db = FakeDb(
            scalar_results=[blocked, entitlement, None],
            get_results=[fake_package()],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["can_approve"] is False
        assert any("diblokir" in b for b in ctx["blockers"])

    def test_pending_no_entitlement(self):
        record = pending_record()
        db = FakeDb(
            scalar_results=[None, None, None],
            get_results=[fake_package()],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["can_approve"] is False
        assert any("tidak memiliki entitlement aktif" in b for b in ctx["blockers"])

    def test_pending_expired_entitlement(self):
        record = pending_record()
        entitlement = fake_entitlement(
            expires_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        )
        db = FakeDb(
            scalar_results=[None, entitlement, None],
            get_results=[fake_package()],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["can_approve"] is False
        assert ctx["current_entitlement_active"] is False
        assert any("entitlement aktif" in b for b in ctx["blockers"])

    def test_approved_request_not_actionable(self):
        record = approved_record()
        entitlement = fake_entitlement()
        db = FakeDb(
            scalar_results=[None, entitlement, None],
            get_results=[fake_package()],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["can_approve"] is False
        assert ctx["can_reject"] is False
        assert any("bukan 'pending'" in b for b in ctx["blockers"])

    def test_happy_path_can_approve(self):
        record = pending_record()
        entitlement = fake_entitlement()
        db = FakeDb(
            scalar_results=[None, entitlement, None],
            get_results=[fake_package()],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["can_approve"] is True
        assert ctx["can_reject"] is True
        assert ctx["blockers"] == []

    def test_package_no_group_id(self):
        record = pending_record()
        entitlement = fake_entitlement()
        pkg = fake_package(group_id=0)
        db = FakeDb(
            scalar_results=[None, entitlement, None],
            get_results=[pkg],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["can_approve"] is False
        assert any("group_id" in b for b in ctx["blockers"])

    def test_retired_package_blocks_approve(self):
        record = pending_record()
        entitlement = fake_entitlement()
        pkg = fake_package(is_visible=0)
        db = FakeDb(
            scalar_results=[None, entitlement, None],
            get_results=[pkg],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["can_approve"] is False
        assert any("retired" in b.lower() for b in ctx["blockers"])

    def test_existing_valid_invite(self):
        record = pending_record()
        entitlement = fake_entitlement()
        existing_invite = SimpleNamespace(
            id=42, is_retired=False, chat_id=GROUP_ID,
            creates_join_request=True, invite_link="https://t.me/+valid",
        )
        db = FakeDb(
            scalar_results=[None, entitlement, existing_invite],
            get_results=[fake_package()],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["can_approve"] is True
        assert ctx["has_existing_personal_invite"] is True
        assert ctx["existing_invite_valid"] is True


class TestApproveRejoin:
    def test_approve_happy_path(self, monkeypatch):
        record = pending_record()
        entitlement = fake_entitlement()
        pkg = fake_package()

        db = FakeDb(
            scalar_results=[record, None, entitlement, None, None],
            get_results=[pkg, pkg],
        )
        fake_action = SimpleNamespace(id=99, status="planned")

        monkeypatch.setattr(service, "enqueue_telegram_action", lambda **kw: fake_action)

        result = service.approve_rejoin(db, owner=owner(), user_id=USER_ID)
        assert result["decision"] == "approve"
        assert result["status"] == "approved"
        assert result["link_reused"] is False
        assert result["telegram_action_id"] == 99
        assert db.commits == 1
        assert any(isinstance(row, AuditLog) for row in db.added)
        audit = [row for row in db.added if isinstance(row, AuditLog)][0]
        assert audit.action == "payment.rejoin.approve"

    def test_approve_reuses_existing_valid_invite(self, monkeypatch):
        record = pending_record()
        entitlement = fake_entitlement()
        pkg = fake_package()
        existing_invite = SimpleNamespace(
            id=42, is_retired=False, chat_id=GROUP_ID,
            creates_join_request=True, invite_link="https://t.me/+valid",
        )

        db = FakeDb(
            scalar_results=[record, None, entitlement, existing_invite, existing_invite],
            get_results=[pkg, pkg],
        )
        fake_action = SimpleNamespace(id=100, status="planned")

        monkeypatch.setattr(service, "enqueue_telegram_action", lambda **kw: fake_action)

        result = service.approve_rejoin(db, owner=owner(), user_id=USER_ID)
        assert result["link_reused"] is True
        assert result["personal_invite_link_id"] == 42

    def test_approve_with_invalid_invite_creates_new(self, monkeypatch):
        record = pending_record()
        entitlement = fake_entitlement()
        pkg = fake_package()
        invalid_invite = SimpleNamespace(
            id=43, is_retired=False, chat_id=GROUP_ID,
            creates_join_request=True, invite_link="invalid-link",
        )

        db = FakeDb(
            scalar_results=[record, None, entitlement, invalid_invite, None],
            get_results=[pkg, pkg],
        )
        fake_action = SimpleNamespace(id=101, status="planned")

        monkeypatch.setattr(service, "enqueue_telegram_action", lambda **kw: fake_action)

        result = service.approve_rejoin(db, owner=owner(), user_id=USER_ID)
        assert result["link_reused"] is False

    def test_approve_blocked_request_not_found(self):
        db = FakeDb(scalar_results=[None])
        with pytest.raises(service.RejoinPendingNotFoundError):
            service.approve_rejoin(db, owner=owner(), user_id=USER_ID)

    def test_approve_already_approved_conflict(self):
        record = approved_record()
        entitlement = fake_entitlement()
        pkg = fake_package()
        db = FakeDb(
            scalar_results=[record, None, entitlement, None],
            get_results=[pkg],
        )
        with pytest.raises(service.RejoinPendingConflictError):
            service.approve_rejoin(db, owner=owner(), user_id=USER_ID)

    def test_approve_no_entitlement_conflict(self):
        record = pending_record()
        db = FakeDb(
            scalar_results=[record, None, None, None],
            get_results=[fake_package()],
        )
        with pytest.raises(service.RejoinPendingConflictError):
            service.approve_rejoin(db, owner=owner(), user_id=USER_ID)

    def test_approve_blocked_user_conflict(self):
        record = pending_record()
        entitlement = fake_entitlement()
        blocked = SimpleNamespace(user_id=USER_ID, is_blocked=True)
        db = FakeDb(
            scalar_results=[record, blocked, entitlement, None],
            get_results=[fake_package()],
        )
        with pytest.raises(service.RejoinPendingConflictError):
            service.approve_rejoin(db, owner=owner(), user_id=USER_ID)

    def test_approve_idempotent_per_cycle(self, monkeypatch):
        record = pending_record()
        entitlement = fake_entitlement()
        pkg = fake_package()
        db = FakeDb(
            scalar_results=[record, None, entitlement, None, None],
            get_results=[pkg, pkg],
        )
        existing_action = SimpleNamespace(id=55, status="planned")
        monkeypatch.setattr(
            service,
            "enqueue_telegram_action",
            lambda **kw: existing_action,
        )

        result1 = service.approve_rejoin(db, owner=owner(), user_id=USER_ID)
        assert result1["telegram_action_id"] == 55


class TestRejectRejoin:
    def test_reject_happy_path(self):
        record = pending_record()
        entitlement = fake_entitlement()
        db = FakeDb(
            scalar_results=[record, None, entitlement, None],
            get_results=[fake_package()],
        )
        result = service.reject_rejoin(
            db, owner=owner(), user_id=USER_ID, reason="Tidak memenuhi syarat."
        )
        assert result["decision"] == "reject"
        assert result["status"] == "rejected"
        assert result["personal_invite_link_id"] is None
        assert result["telegram_action_id"] is None
        assert db.commits == 1
        audit = [row for row in db.added if isinstance(row, AuditLog)][0]
        assert audit.action == "payment.rejoin.reject"

    def test_reject_not_found(self):
        db = FakeDb(scalar_results=[None])
        with pytest.raises(service.RejoinPendingNotFoundError):
            service.reject_rejoin(db, owner=owner(), user_id=USER_ID, reason="test")

    def test_reject_already_rejected_conflict(self):
        record = pending_record(data={
            "package_id": PACKAGE_ID,
            "status": "rejected",
            "reject_reason": "sebelumnya",
        })
        entitlement = fake_entitlement()
        db = FakeDb(
            scalar_results=[record, None, entitlement, None],
            get_results=[fake_package()],
        )
        with pytest.raises(service.RejoinPendingConflictError):
            service.reject_rejoin(db, owner=owner(), user_id=USER_ID, reason="lagi")

    def test_reject_already_approved_conflict(self):
        record = approved_record()
        entitlement = fake_entitlement()
        db = FakeDb(
            scalar_results=[record, None, entitlement, None],
            get_results=[fake_package()],
        )
        with pytest.raises(service.RejoinPendingConflictError):
            service.reject_rejoin(db, owner=owner(), user_id=USER_ID, reason="test")

    def test_reject_no_side_effects(self):
        record = pending_record()
        entitlement = fake_entitlement()
        db = FakeDb(
            scalar_results=[record, None, entitlement, None],
            get_results=[fake_package()],
        )
        service.reject_rejoin(db, owner=owner(), user_id=USER_ID, reason="Tidak sesuai.")
        added_types = {type(r).__name__ for r in db.added}
        assert added_types == {"AuditLog"}


class TestSchemaValidation:
    def test_approve_confirmation_must_be_approve(self):
        req = RejoinPendingApproveRequest(confirmation="APPROVE")
        assert req.confirmation == "APPROVE"

    def test_reject_reason_is_trimmed(self):
        req = RejoinPendingRejectRequest(
            confirmation="REJECT", reason="  bukti tidak valid  "
        )
        assert req.reason == "bukti tidak valid"

    def test_reject_reason_min_length(self):
        with pytest.raises(Exception):
            RejoinPendingRejectRequest(confirmation="REJECT", reason="ab")
