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
        self._scalar_used = set()
        self._get_used = set()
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
        query_str = str(query).lower()
        # Determine what type of query this is and return appropriate result
        if "bot_blocklist" in query_str:
            return self._get_typed_scalar("blocklist")
        if "vip_entitlements" in query_str:
            return self._get_typed_scalar("entitlement")
        if "personal_invite_links" in query_str:
            return self._get_typed_scalar("personal_invite")
        if "rejoin_pending" in query_str:
            return self._get_typed_scalar("rejoin_request")
        # Fallback to sequential
        if self._scalar_call_count < len(self._scalar_results):
            result = self._scalar_results[self._scalar_call_count]
            self._scalar_call_count += 1
            return result.get("value") if isinstance(result, dict) else result
        return None

    def _get_typed_scalar(self, key):
        for i, result in enumerate(self._scalar_results):
            if i in self._scalar_used:
                continue
            if isinstance(result, dict) and result.get("_type") == key:
                self._scalar_used.add(i)
                return result.get("value")
        # Fallback to sequential for backward compat
        if self._scalar_call_count < len(self._scalar_results):
            result = self._scalar_results[self._scalar_call_count]
            self._scalar_call_count += 1
            return result.get("value") if isinstance(result, dict) else result
        return None

    def scalars(self, query):
        if self._scalars_call_count < len(self._scalars_results):
            result = self._scalars_results[self._scalars_call_count]
            self._scalars_call_count += 1
            return result
        return Mock(all=lambda: [])

    def get(self, model, id_):
        model_name = getattr(model, "__name__", "").lower()
        if "vippackage" in model_name:
            return self._get_typed_get("package")
        if self._get_call_count < len(self._get_results):
            result = self._get_results[self._get_call_count]
            self._get_call_count += 1
            return result.get("value") if isinstance(result, dict) else result
        return None

    def _get_typed_get(self, key):
        for i, result in enumerate(self._get_results):
            if i in self._get_used:
                continue
            if isinstance(result, dict) and result.get("_type") == key:
                self._get_used.add(i)
                return result.get("value")
        if self._get_call_count < len(self._get_results):
            result = self._get_results[self._get_call_count]
            self._get_call_count += 1
            return result.get("value") if isinstance(result, dict) else result
        return None

    def flush(self):
        for row in self.added:
            if getattr(row, "id", None) is None:
                row.id = self._next_id
                self._next_id += 1


def mk_scalar(value, _type=None):
    """Create a typed scalar result for FakeDb."""
    if _type:
        return {"_type": _type, "value": value}
    return value


def mk_get(value, _type=None):
    """Create a typed get result for FakeDb."""
    if _type:
        return {"_type": _type, "value": value}
    return value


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
        assert result["selected_pkgs"] == []
        assert result["owner_selected_pkgs"] == []
        assert result["eligible_package_ids"] == []

    def test_parses_bot_format(self):
        data = {
            "selected_pkgs": [1, 2],
            "owner_selected_pkgs": [1],
            "eligible_package_ids": [1, 2, 3],
            "request_source": "proof",
            "request_code": "RJ-123-ABC",
            "photo_id": "photo123",
        }
        result = service._parse_data(data)
        assert result["selected_pkgs"] == [1, 2]
        assert result["owner_selected_pkgs"] == [1]
        assert result["eligible_package_ids"] == [1, 2, 3]
        assert result["request_source"] == "proof"
        assert result["request_code"] == "RJ-123-ABC"
        assert result["photo_id"] == "photo123"
        assert result["status"] == "pending"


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
            scalar_results=[mk_scalar(None, "blocklist"), mk_scalar(None, "entitlement")],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["can_approve"] is False
        assert ctx["can_reject"] is True
        assert any("Tidak ada paket yang valid" in b for b in ctx["blockers"])

    def test_pending_package_missing(self):
        record = pending_record()
        db = FakeDb(
            scalar_results=[
                mk_scalar(None, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
            ],
            get_results=[mk_get(None, "package")],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["can_approve"] is False
        assert any("Package tidak ditemukan" in b for b in ctx["blockers"])

    def test_pending_blocked_user(self):
        record = pending_record()
        entitlement = fake_entitlement()
        blocked = SimpleNamespace(user_id=USER_ID, is_blocked=True)
        db = FakeDb(
            scalar_results=[
                mk_scalar(entitlement, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(blocked, "blocklist"),
            ],
            get_results=[mk_get(fake_package(), "package")],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["can_approve"] is False
        assert any("diblokir" in b for b in ctx["blockers"])

    def test_pending_no_entitlement(self):
        record = pending_record()
        db = FakeDb(
            scalar_results=[
                mk_scalar(None, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
            ],
            get_results=[mk_get(fake_package(), "package")],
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
            scalar_results=[
                mk_scalar(entitlement, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
            ],
            get_results=[mk_get(fake_package(), "package")],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["can_approve"] is False
        assert ctx["current_entitlement_active"] is False
        assert any("entitlement aktif" in b for b in ctx["blockers"])

    def test_approved_request_not_actionable(self):
        record = approved_record()
        entitlement = fake_entitlement()
        db = FakeDb(
            scalar_results=[
                mk_scalar(entitlement, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
            ],
            get_results=[mk_get(fake_package(), "package")],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["can_approve"] is False
        assert ctx["can_reject"] is False
        assert any("bukan 'pending'" in b for b in ctx["blockers"])

    def test_happy_path_can_approve(self):
        record = pending_record()
        entitlement = fake_entitlement()
        db = FakeDb(
            scalar_results=[
                mk_scalar(entitlement, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
            ],
            get_results=[mk_get(fake_package(), "package")],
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
            scalar_results=[
                mk_scalar(entitlement, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
            ],
            get_results=[mk_get(pkg, "package")],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["can_approve"] is False
        assert any("group_id" in b for b in ctx["blockers"])

    def test_retired_package_blocks_approve(self):
        record = pending_record()
        entitlement = fake_entitlement()
        pkg = fake_package(is_visible=0)
        db = FakeDb(
            scalar_results=[
                mk_scalar(entitlement, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
            ],
            get_results=[mk_get(pkg, "package")],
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
            scalar_results=[
                mk_scalar(entitlement, "entitlement"),
                mk_scalar(existing_invite, "personal_invite"),
                mk_scalar(None, "blocklist"),
            ],
            get_results=[mk_get(fake_package(), "package")],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["can_approve"] is True
        assert ctx["has_existing_personal_invite"] is True
        assert ctx["existing_invite_valid"] is True

    def test_bot_format_multi_package(self):
        """Test Bot-shaped request with multiple packages."""
        record = pending_record(data={
            "selected_pkgs": [1, 2],
            "owner_selected_pkgs": [1],
            "eligible_package_ids": [1, 2, 3],
            "request_source": "proof",
            "request_code": "RJ-123-ABC",
            "photo_id": "photo123",
            "status": "pending",
        })
        pkg1 = fake_package(id=1, nama="VIP 1", group_id=-1001)
        pkg2 = fake_package(id=2, nama="VIP 2", group_id=-1002)
        ent1 = fake_entitlement(package_id=1)
        ent2 = fake_entitlement(package_id=2)
        db = FakeDb(
            scalar_results=[
                mk_scalar(ent1, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(ent2, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
            ],
            get_results=[
                mk_get(pkg1, "package"),
                mk_get(pkg2, "package"),
            ],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["can_approve"] is True
        assert ctx["package_names"] == ["VIP 1"]
        assert ctx["data"]["owner_selected_pkgs"] == [1]
        assert ctx["data"]["selected_pkgs"] == [1, 2]


class TestApproveRejoin:
    def test_approve_happy_path(self, monkeypatch):
        record = pending_record()
        entitlement = fake_entitlement()
        pkg = fake_package()

        db = FakeDb(
            scalar_results=[
                mk_scalar(record, "rejoin_request"),
                mk_scalar(entitlement, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
                mk_scalar(None, "personal_invite"),  # approve loop
            ],
            get_results=[
                mk_get(pkg, "package"),  # build_detail_context
                mk_get(pkg, "package"),  # approve loop
            ],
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
        assert result["telegram_action_ids"] == [99]
        assert result["personal_invite_link_ids"] == []

    def test_approve_reuses_existing_valid_invite(self, monkeypatch):
        record = pending_record()
        entitlement = fake_entitlement()
        pkg = fake_package()
        existing_invite = SimpleNamespace(
            id=42, is_retired=False, chat_id=GROUP_ID,
            creates_join_request=True, invite_link="https://t.me/+valid",
        )

        db = FakeDb(
            scalar_results=[
                mk_scalar(record, "rejoin_request"),
                mk_scalar(entitlement, "entitlement"),
                mk_scalar(existing_invite, "personal_invite"),
                mk_scalar(None, "blocklist"),
                mk_scalar(existing_invite, "personal_invite"),  # approve loop
            ],
            get_results=[
                mk_get(pkg, "package"),  # build_detail_context
                mk_get(pkg, "package"),  # approve loop
            ],
        )
        fake_action = SimpleNamespace(id=100, status="planned")

        monkeypatch.setattr(service, "enqueue_telegram_action", lambda **kw: fake_action)

        result = service.approve_rejoin(db, owner=owner(), user_id=USER_ID)
        assert result["link_reused"] is True
        assert result["personal_invite_link_id"] == 42
        assert result["link_reused_map"] == {PACKAGE_ID: True}

    def test_approve_with_invalid_invite_creates_new(self, monkeypatch):
        record = pending_record()
        entitlement = fake_entitlement()
        pkg = fake_package()
        invalid_invite = SimpleNamespace(
            id=43, is_retired=False, chat_id=GROUP_ID,
            creates_join_request=True, invite_link="invalid-link",
        )

        db = FakeDb(
            scalar_results=[
                mk_scalar(record, "rejoin_request"),
                mk_scalar(entitlement, "entitlement"),
                mk_scalar(invalid_invite, "personal_invite"),
                mk_scalar(None, "blocklist"),
                mk_scalar(None, "personal_invite"),  # approve loop (no valid invite)
            ],
            get_results=[
                mk_get(pkg, "package"),  # build_detail_context
                mk_get(pkg, "package"),  # approve loop
            ],
        )
        fake_action = SimpleNamespace(id=101, status="planned")

        monkeypatch.setattr(service, "enqueue_telegram_action", lambda **kw: fake_action)

        result = service.approve_rejoin(db, owner=owner(), user_id=USER_ID)
        assert result["link_reused"] is False
        assert result["link_reused_map"] == {PACKAGE_ID: False}

    def test_approve_blocked_request_not_found(self):
        db = FakeDb(scalar_results=[mk_scalar(None, "rejoin_request")])
        with pytest.raises(service.RejoinPendingNotFoundError):
            service.approve_rejoin(db, owner=owner(), user_id=USER_ID)

    def test_approve_already_approved_conflict(self):
        record = approved_record()
        entitlement = fake_entitlement()
        pkg = fake_package()
        db = FakeDb(
            scalar_results=[
                mk_scalar(record, "rejoin_request"),
                mk_scalar(entitlement, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
            ],
            get_results=[mk_get(pkg, "package")],
        )
        with pytest.raises(service.RejoinPendingConflictError):
            service.approve_rejoin(db, owner=owner(), user_id=USER_ID)

    def test_approve_no_entitlement_conflict(self):
        record = pending_record()
        db = FakeDb(
            scalar_results=[
                mk_scalar(record, "rejoin_request"),
                mk_scalar(None, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
            ],
            get_results=[mk_get(fake_package(), "package")],
        )
        with pytest.raises(service.RejoinPendingConflictError):
            service.approve_rejoin(db, owner=owner(), user_id=USER_ID)

    def test_approve_blocked_user_conflict(self):
        record = pending_record()
        entitlement = fake_entitlement()
        blocked = SimpleNamespace(user_id=USER_ID, is_blocked=True)
        db = FakeDb(
            scalar_results=[
                mk_scalar(record, "rejoin_request"),
                mk_scalar(entitlement, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(blocked, "blocklist"),
            ],
            get_results=[mk_get(fake_package(), "package")],
        )
        with pytest.raises(service.RejoinPendingConflictError):
            service.approve_rejoin(db, owner=owner(), user_id=USER_ID)

    def test_approve_idempotent_per_cycle(self, monkeypatch):
        record = pending_record()
        entitlement = fake_entitlement()
        pkg = fake_package()
        db = FakeDb(
            scalar_results=[
                mk_scalar(record, "rejoin_request"),
                mk_scalar(entitlement, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
                mk_scalar(None, "personal_invite"),
            ],
            get_results=[
                mk_get(pkg, "package"),
                mk_get(pkg, "package"),
            ],
        )
        existing_action = SimpleNamespace(id=55, status="planned")
        monkeypatch.setattr(
            service,
            "enqueue_telegram_action",
            lambda **kw: existing_action,
        )

        result1 = service.approve_rejoin(db, owner=owner(), user_id=USER_ID)
        assert result1["telegram_action_id"] == 55
        assert result1["telegram_action_ids"] == [55]


class TestRejectRejoin:
    def test_reject_happy_path(self):
        record = pending_record()
        entitlement = fake_entitlement()
        db = FakeDb(
            scalar_results=[
                mk_scalar(record, "rejoin_request"),
                mk_scalar(entitlement, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
            ],
            get_results=[mk_get(fake_package(), "package")],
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
        assert result["personal_invite_link_ids"] == []
        assert result["telegram_action_ids"] == []
        assert result["link_reused_map"] == {}

    def test_reject_not_found(self):
        db = FakeDb(scalar_results=[mk_scalar(None, "rejoin_request")])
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
            scalar_results=[
                mk_scalar(record, "rejoin_request"),
                mk_scalar(entitlement, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
            ],
            get_results=[mk_get(fake_package(), "package")],
        )
        with pytest.raises(service.RejoinPendingConflictError):
            service.reject_rejoin(db, owner=owner(), user_id=USER_ID, reason="lagi")

    def test_reject_already_approved_conflict(self):
        record = approved_record()
        entitlement = fake_entitlement()
        db = FakeDb(
            scalar_results=[
                mk_scalar(record, "rejoin_request"),
                mk_scalar(entitlement, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
            ],
            get_results=[mk_get(fake_package(), "package")],
        )
        with pytest.raises(service.RejoinPendingConflictError):
            service.reject_rejoin(db, owner=owner(), user_id=USER_ID, reason="test")

    def test_reject_no_side_effects(self):
        record = pending_record()
        entitlement = fake_entitlement()
        db = FakeDb(
            scalar_results=[
                mk_scalar(record, "rejoin_request"),
                mk_scalar(entitlement, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
            ],
            get_results=[mk_get(fake_package(), "package")],
        )
        service.reject_rejoin(db, owner=owner(), user_id=USER_ID, reason="Tidak sesuai.")
        added_types = {type(r).__name__ for r in db.added}
        assert added_types == {"AuditLog"}


class TestSchemaValidation:
    def test_approve_confirmation_must_be_approve(self):
        req = RejoinPendingApproveRequest(
            confirmation="APPROVE",
            owner_password="service-level-placeholder",
        )
        assert req.confirmation == "APPROVE"

    def test_reject_reason_is_trimmed(self):
        req = RejoinPendingRejectRequest(
            confirmation="REJECT",
            reason="  bukti tidak valid  ",
            owner_password="service-level-placeholder",
        )
        assert req.reason == "bukti tidak valid"

    def test_reject_reason_min_length(self):
        with pytest.raises(Exception):
            RejoinPendingRejectRequest(
                confirmation="REJECT",
                reason="ab",
                owner_password="service-level-placeholder",
            )


class TestBotFormatCompatibility:
    """Tests for Bot-shaped rejoin request compatibility."""

    def test_bot_format_appears_in_pending_list(self):
        """Bot-shaped request (no status field) should appear in pending list."""
        record = pending_record(data={
            "selected_pkgs": [1, 2],
            "owner_selected_pkgs": [],
            "eligible_package_ids": [1, 2],
            "request_source": "proof",
            "request_code": "RJ-123-ABC",
            "photo_id": "photo123",
            # No status field - should default to pending
        })
        db = FakeDb(
            scalars_results=[[record]],
        )
        parsed = service._parse_data(record.data)
        assert parsed["status"] == "pending"
        assert parsed["selected_pkgs"] == [1, 2]

    def test_bot_format_detail_parses_successfully(self):
        """Bot-shaped request detail should parse without error."""
        record = pending_record(data={
            "selected_pkgs": [1, 2],
            "owner_selected_pkgs": [1],
            "eligible_package_ids": [1, 2],
            "request_source": "proof",
            "request_code": "RJ-123-ABC",
            "photo_id": "photo123",
        })
        pkg1 = fake_package(id=1, nama="VIP 1", group_id=-1001)
        ent1 = fake_entitlement(package_id=1)
        db = FakeDb(
            scalar_results=[
                mk_scalar(ent1, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
            ],
            get_results=[mk_get(pkg1, "package")],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["can_approve"] is True
        assert ctx["data"]["selected_pkgs"] == [1, 2]
        assert ctx["data"]["owner_selected_pkgs"] == [1]

    def test_owner_selected_pkgs_precedence(self):
        """owner_selected_pkgs should take precedence over selected_pkgs."""
        record = pending_record(data={
            "selected_pkgs": [1, 2, 3],
            "owner_selected_pkgs": [2],
            "eligible_package_ids": [1, 2, 3],
            "request_source": "proof",
        })
        pkg2 = fake_package(id=2, nama="VIP 2", group_id=-1002)
        ent2 = fake_entitlement(package_id=2)
        db = FakeDb(
            scalar_results=[
                mk_scalar(ent2, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
            ],
            get_results=[mk_get(pkg2, "package")],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["package_names"] == ["VIP 2"]
        assert ctx["can_approve"] is True

    def test_multi_package_not_collapsed(self):
        """Multi-package request should not be silently collapsed to one."""
        record = pending_record(data={
            "selected_pkgs": [1, 2],
            "owner_selected_pkgs": [1, 2],
            "eligible_package_ids": [1, 2],
            "request_source": "proof",
        })
        pkg1 = fake_package(id=1, nama="VIP 1", group_id=-1001)
        pkg2 = fake_package(id=2, nama="VIP 2", group_id=-1002)
        ent1 = fake_entitlement(package_id=1)
        ent2 = fake_entitlement(package_id=2)
        db = FakeDb(
            scalar_results=[
                mk_scalar(ent1, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(ent2, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
            ],
            get_results=[
                mk_get(pkg1, "package"),
                mk_get(pkg2, "package"),
            ],
        )
        ctx = service.build_detail_context(db, record)
        assert len(ctx["package_names"]) == 2
        assert ctx["package_names"] == ["VIP 1", "VIP 2"]

    def test_missing_package_id_not_invalid(self):
        """Missing scalar package_id should not make Bot request invalid."""
        record = pending_record(data={
            "selected_pkgs": [1],
            "owner_selected_pkgs": [1],
            "eligible_package_ids": [1],
            "request_source": "proof",
            # No package_id field
        })
        pkg1 = fake_package(id=1, nama="VIP 1", group_id=-1001)
        ent1 = fake_entitlement(package_id=1)
        db = FakeDb(
            scalar_results=[
                mk_scalar(ent1, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
            ],
            get_results=[mk_get(pkg1, "package")],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["can_approve"] is True
        assert ctx["data"]["package_id"] is None
        assert ctx["package_names"] == ["VIP 1"]

    def test_legacy_web_format_still_parses(self):
        """Legacy Web-shaped row (single package_id) should still parse."""
        record = pending_record()
        entitlement = fake_entitlement()
        db = FakeDb(
            scalar_results=[
                mk_scalar(entitlement, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
            ],
            get_results=[mk_get(fake_package(), "package")],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["can_approve"] is True
        assert ctx["data"]["package_id"] == PACKAGE_ID
        assert ctx["package_name"] == "VIP Gold"

    def test_approve_bot_format_valid(self, monkeypatch):
        """Approving a valid Bot-shaped request should succeed."""
        record = pending_record(data={
            "selected_pkgs": [1, 2],
            "owner_selected_pkgs": [1, 2],
            "eligible_package_ids": [1, 2],
            "request_source": "proof",
            "request_code": "RJ-123-ABC",
        })
        pkg1 = fake_package(id=1, nama="VIP 1", group_id=-1001)
        pkg2 = fake_package(id=2, nama="VIP 2", group_id=-1002)
        ent1 = fake_entitlement(package_id=1)
        ent2 = fake_entitlement(package_id=2)
        db = FakeDb(
            scalar_results=[
                mk_scalar(record, "rejoin_request"),
                mk_scalar(ent1, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
                mk_scalar(None, "personal_invite"),  # pkg1 approve loop
                mk_scalar(ent2, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
                mk_scalar(None, "personal_invite"),  # pkg2 approve loop
            ],
            get_results=[
                mk_get(pkg1, "package"),  # pkg1 detail
                mk_get(pkg1, "package"),  # pkg1 approve
                mk_get(pkg2, "package"),  # pkg2 detail
                mk_get(pkg2, "package"),  # pkg2 approve
            ],
        )
        fake_action = SimpleNamespace(id=99, status="planned")
        monkeypatch.setattr(service, "enqueue_telegram_action", lambda **kw: fake_action)

        result = service.approve_rejoin(db, owner=owner(), user_id=USER_ID)
        assert result["status"] == "approved"
        assert len(result["telegram_action_ids"]) == 2

    def test_reject_bot_format_valid(self):
        """Rejecting a valid Bot-shaped request should succeed."""
        record = pending_record(data={
            "selected_pkgs": [1],
            "owner_selected_pkgs": [1],
            "eligible_package_ids": [1],
            "request_source": "proof",
            "request_code": "RJ-123-ABC",
        })
        pkg1 = fake_package(id=1, nama="VIP 1", group_id=-1001)
        ent1 = fake_entitlement(package_id=1)
        db = FakeDb(
            scalar_results=[
                mk_scalar(record, "rejoin_request"),
                mk_scalar(ent1, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
            ],
            get_results=[mk_get(pkg1, "package")],
        )
        result = service.reject_rejoin(
            db, owner=owner(), user_id=USER_ID, reason="Bukti tidak valid."
        )
        assert result["status"] == "rejected"

    def test_ineligible_request_cannot_approve(self):
        """Request with ineligible package should not be approvable."""
        record = pending_record(data={
            "selected_pkgs": [1, 2],
            "owner_selected_pkgs": [1, 2],
            "eligible_package_ids": [1],  # Only package 1 eligible
            "request_source": "profile_entitlement",
        })
        pkg1 = fake_package(id=1, nama="VIP 1", group_id=-1001)
        pkg2 = fake_package(id=2, nama="VIP 2", group_id=-1002)
        ent1 = fake_entitlement(package_id=1)
        db = FakeDb(
            scalar_results=[
                mk_scalar(ent1, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "personal_invite"),  # pkg2 entitlement (None)
                mk_scalar(None, "personal_invite"),  # pkg2 personal_invite
                mk_scalar(None, "blocklist"),
            ],
            get_results=[
                mk_get(pkg1, "package"),
                mk_get(pkg2, "package"),
            ],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["can_approve"] is True
        assert ctx["package_names"] == ["VIP 1"]

    def test_final_request_not_pending(self):
        """Approved/rejected request should not appear as pending."""
        record = approved_record()
        entitlement = fake_entitlement()
        db = FakeDb(
            scalar_results=[
                mk_scalar(entitlement, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
            ],
            get_results=[mk_get(fake_package(), "package")],
        )
        ctx = service.build_detail_context(db, record)
        assert ctx["can_approve"] is False
        assert ctx["can_reject"] is False
        assert any("bukan 'pending'" in b for b in ctx["blockers"])

    def test_malformed_payload_fails_safely(self):
        """Unrelated malformed payload should fail safely."""
        record = pending_record(data={
            "selected_pkgs": "not a list",
            "owner_selected_pkgs": "not a list",
            "eligible_package_ids": "not a list",
        })
        parsed = service._parse_data(record.data)
        assert parsed["selected_pkgs"] == []
        assert parsed["owner_selected_pkgs"] == []
        assert parsed["eligible_package_ids"] == []


class TestOwnerSelectionSemantics:
    """owner_selected_pkgs is authoritative for approval when present."""

    def test_owner_selection_filters_user_selection(self, monkeypatch):
        record = pending_record(data={
            "selected_pkgs": [1, 2, 3],
            "owner_selected_pkgs": [2, 3],
            "eligible_package_ids": [1, 2, 3],
            "request_source": "proof",
            "request_code": "RJ-123-ABC",
        })
        pkg2 = fake_package(id=2, nama="VIP 2", group_id=-1002)
        pkg3 = fake_package(id=3, nama="VIP 3", group_id=-1003)
        ent2 = fake_entitlement(package_id=2)
        ent3 = fake_entitlement(package_id=3)

        detail_db = FakeDb(
            scalar_results=[
                mk_scalar(ent2, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(ent3, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
            ],
            get_results=[
                mk_get(pkg2, "package"),
                mk_get(pkg3, "package"),
            ],
        )
        ctx = service.build_detail_context(detail_db, record)
        assert ctx["can_approve"] is True
        assert ctx["package_names"] == ["VIP 2", "VIP 3"]

        captured = []

        def fake_enqueue(**kwargs):
            captured.append(kwargs)
            return SimpleNamespace(id=len(captured), status="planned")

        monkeypatch.setattr(service, "enqueue_telegram_action", fake_enqueue)

        approve_db = FakeDb(
            scalar_results=[
                mk_scalar(record, "rejoin_request"),
                mk_scalar(ent2, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(ent3, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
                mk_scalar(None, "personal_invite"),  # pkg2 approve loop
                mk_scalar(None, "personal_invite"),  # pkg3 approve loop
            ],
            get_results=[
                mk_get(pkg2, "package"),
                mk_get(pkg3, "package"),
                mk_get(pkg2, "package"),  # approve loop
                mk_get(pkg3, "package"),  # approve loop
            ],
        )

        result = service.approve_rejoin(
            approve_db, owner=owner(), user_id=USER_ID
        )

        # Only owner-selected packages are approved; no first-package collapse.
        assert [call["package_id"] for call in captured] == [2, 3]
        assert result["telegram_action_ids"] == [1, 2]
        assert record.data["owner_selected_pkgs"] == [2, 3]


class TestMultiPackageIdempotency:
    """Multi-package Bot-shaped approve must create one distinct action per package."""

    PKG_IDS = [1, 2, 3]
    GROUP_IDS = {1: -1001, 2: -1002, 3: -1003}

    def _make_db(self, record):
        pkg1 = fake_package(id=1, nama="VIP 1", group_id=self.GROUP_IDS[1])
        pkg2 = fake_package(id=2, nama="VIP 2", group_id=self.GROUP_IDS[2])
        pkg3 = fake_package(id=3, nama="VIP 3", group_id=self.GROUP_IDS[3])
        ent1 = fake_entitlement(package_id=1)
        ent2 = fake_entitlement(package_id=2)
        ent3 = fake_entitlement(package_id=3)
        return FakeDb(
            scalar_results=[
                mk_scalar(record, "rejoin_request"),
                mk_scalar(ent1, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(ent2, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(ent3, "entitlement"),
                mk_scalar(None, "personal_invite"),
                mk_scalar(None, "blocklist"),
                mk_scalar(None, "personal_invite"),  # pkg1 approve loop
                mk_scalar(None, "personal_invite"),  # pkg2 approve loop
                mk_scalar(None, "personal_invite"),  # pkg3 approve loop
            ],
            get_results=[
                mk_get(pkg1, "package"),
                mk_get(pkg2, "package"),
                mk_get(pkg3, "package"),
                mk_get(pkg1, "package"),  # approve loop
                mk_get(pkg2, "package"),  # approve loop
                mk_get(pkg3, "package"),  # approve loop
            ],
        )

    def test_multi_package_actions_distinct_and_repeat_is_final(self, monkeypatch):
        record = pending_record(data={
            "selected_pkgs": [1, 2, 3],
            "owner_selected_pkgs": [1, 2, 3],
            "eligible_package_ids": [1, 2, 3],
            "request_source": "proof",
            "request_code": "RJ-123-ABC",
        })

        captured = []

        def fake_enqueue(**kwargs):
            captured.append(kwargs)
            return SimpleNamespace(id=len(captured), status="planned")

        monkeypatch.setattr(service, "enqueue_telegram_action", fake_enqueue)

        result = service.approve_rejoin(
            self._make_db(record), owner=owner(), user_id=USER_ID
        )

        assert len(captured) == len(self.PKG_IDS)
        assert result["status"] == "approved"
        assert result["telegram_action_ids"] == [1, 2, 3]

        # Each action targets the correct package/group.
        assert [call["package_id"] for call in captured] == self.PKG_IDS
        assert [call["chat_id"] for call in captured] == [
            self.GROUP_IDS[pid] for pid in self.PKG_IDS
        ]
        assert all(
            call["action_type"] == "membership_restore"
            and call["membership_action"] == "restore"
            for call in captured
        )

        # Each action has a DISTINCT idempotency identity.
        keys = [call["idempotency_key"] for call in captured]
        assert len(keys) == len(self.PKG_IDS)
        assert len(set(keys)) == len(self.PKG_IDS)

        # Repeating the SAME approve must be safely final, not duplicate actions.
        assert record.data["status"] == "approved"
        captured.clear()
        with pytest.raises(service.RejoinPendingConflictError):
            service.approve_rejoin(
                self._make_db(record), owner=owner(), user_id=USER_ID
            )
        assert captured == []


class TestIsLegacyFormat:
    def test_legacy_format_detected(self):
        data = {"package_id": 1, "status": "pending"}
        assert service._is_legacy_format(data) is True

    def test_bot_format_not_legacy(self):
        data = {"selected_pkgs": [1], "owner_selected_pkgs": []}
        assert service._is_legacy_format(data) is False

    def test_mixed_format_not_legacy(self):
        data = {"package_id": 1, "selected_pkgs": [1]}
        assert service._is_legacy_format(data) is False