from datetime import (
    datetime,
    timezone,
)

import pytest
from pydantic import ValidationError

from app.models import (
    AdminRole,
    AdminUser,
    AuditLog,
    PaymentSettings,
)
from app.schemas.payment_settings import (
    PaymentSettingsUpdateRequest,
)
from app.services.payment_settings_service import (
    PaymentSettingsNotFoundError,
    get_payment_settings,
    update_payment_settings,
)


def make_owner() -> AdminUser:
    return AdminUser(
        id=1,
        username="owner-test",
        password_hash="test",
        role=AdminRole.OWNER,
        is_active=True,
    )


def make_settings() -> PaymentSettings:
    now = datetime.now(
        timezone.utc
    )

    return PaymentSettings(
        id=1,
        maintenance_mode=False,
        dana_number="old-dana",
        qris_file_id="old-qris",
        banner_file_id="old-banner",
        main_caption="old-caption",
        created_at=now,
        updated_at=now,
    )


class FakeDb:
    def __init__(
        self,
        row,
    ):
        self.row = row
        self.added = []
        self.commits = 0
        self.rollbacks = 0
        self.refreshes = 0

    def get(
        self,
        model,
        primary_key,
    ):
        assert (
            model
            is PaymentSettings
        )

        assert primary_key == 1

        return self.row

    def add(
        self,
        row,
    ):
        self.added.append(
            row
        )

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def refresh(
        self,
        row,
    ):
        self.refreshes += 1


def test_update_confirmation_required():
    with pytest.raises(
        ValidationError
    ):
        PaymentSettingsUpdateRequest(
            maintenance_mode=False,
            dana_number=None,
            qris_file_id=None,
            banner_file_id=None,
            main_caption=None,
            reason="test update",
            confirmation="WRONG",
        )


def test_blank_values_normalized():
    payload = (
        PaymentSettingsUpdateRequest(
            maintenance_mode=False,
            dana_number="   ",
            qris_file_id=" ",
            banner_file_id="",
            main_caption="   ",
            reason="test update",
            confirmation="UPDATE",
        )
    )

    assert (
        payload.dana_number
        is None
    )

    assert (
        payload.qris_file_id
        is None
    )

    assert (
        payload.banner_file_id
        is None
    )

    assert payload.main_caption is None


def test_update_audit_redacts_values():
    row = make_settings()
    db = FakeDb(row)

    payload = (
        PaymentSettingsUpdateRequest(
            maintenance_mode=True,
            dana_number="new-dana-value",
            qris_file_id="new-qris-value",
            banner_file_id=(
                "new-banner-value"
            ),
            main_caption="new-main-caption",
            reason="operational update",
            confirmation="UPDATE",
        )
    )

    updated, changed = (
        update_payment_settings(
            db=db,
            owner=make_owner(),
            payload=payload,
        )
    )

    assert (
        updated.maintenance_mode
        is True
    )

    assert set(changed) == {
        "maintenance_mode",
        "dana_number",
        "qris_file_id",
        "banner_file_id",
        "main_caption",
    }

    audits = [
        item
        for item in db.added
        if isinstance(
            item,
            AuditLog,
        )
    ]

    assert len(audits) == 1

    audit = audits[0]

    audit_text = str(
        audit.details
    )

    assert (
        "new-dana-value"
        not in audit_text
    )

    assert (
        "new-qris-value"
        not in audit_text
    )

    assert (
        "new-banner-value"
        not in audit_text
    )

    assert "new-main-caption" not in audit_text

    assert (
        audit.details[
            "changed_fields"
        ]
        == changed
    )

    assert db.commits == 1
    assert db.refreshes == 1


def test_no_change_has_no_audit():
    row = make_settings()
    db = FakeDb(row)

    payload = (
        PaymentSettingsUpdateRequest(
            maintenance_mode=False,
            dana_number="old-dana",
            qris_file_id="old-qris",
            banner_file_id=(
                "old-banner"
            ),
            main_caption="old-caption",
            reason="no change test",
            confirmation="UPDATE",
        )
    )

    _, changed = (
        update_payment_settings(
            db=db,
            owner=make_owner(),
            payload=payload,
        )
    )

    assert changed == []
    assert db.added == []
    assert db.commits == 0


def test_missing_settings_rejected():
    db = FakeDb(None)

    with pytest.raises(
        PaymentSettingsNotFoundError
    ):
        get_payment_settings(
            db
        )
