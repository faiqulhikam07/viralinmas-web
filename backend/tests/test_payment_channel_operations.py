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
    PaymentChannel,
    PaymentChannelPurpose,
    PaymentChannelStatus,
    TelegramChannelAccessType,
)
from app.schemas.payment_channels import (
    PaymentChannelCreate,
    PaymentChannelUpdate,
)
from app.services.payment_channels_service import (
    create_payment_channel,
    update_payment_channel,
)


def make_owner() -> AdminUser:
    return AdminUser(
        id=1,
        username="owner-test",
        password_hash="test",
        role=AdminRole.OWNER,
        is_active=True,
    )


def make_channel() -> PaymentChannel:
    now = datetime.now(
        timezone.utc
    )

    return PaymentChannel(
        id=10,
        name="Legacy Channel",
        purpose=(
            PaymentChannelPurpose.CONNECTED
        ),
        access_type=(
            TelegramChannelAccessType.PRIVATE
        ),
        chat_id=-1001234567890,
        username=None,
        link="https://t.me/+legacy-test",
        status=(
            PaymentChannelStatus.ACTIVE
        ),
        last_checked_at=now,
        created_at=now,
        updated_at=now,
    )


class FakeDb:
    def __init__(
        self,
        row=None,
    ):
        self.row = row
        self.added = []
        self.commits = 0
        self.rollbacks = 0
        self.refreshes = 0
        self.flushes = 0

    def add(
        self,
        row,
    ):
        self.added.append(row)

    def flush(self):
        self.flushes += 1

        for row in self.added:
            if (
                isinstance(
                    row,
                    PaymentChannel,
                )
                and row.id is None
            ):
                row.id = 99

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def refresh(
        self,
        row,
    ):
        self.refreshes += 1


def test_channel_confirmation_required():
    with pytest.raises(
        ValidationError
    ):
        PaymentChannelCreate(
            name="Test",
            purpose="connected",
            access_type="private",
            chat_id=-1001,
            username=None,
            link=None,
            reason="test",
            confirmation="WRONG",
        )


def test_channel_identifier_required():
    with pytest.raises(
        ValidationError
    ):
        PaymentChannelCreate(
            name="Test",
            purpose="connected",
            access_type="private",
            chat_id=None,
            username=None,
            link=None,
            reason="test",
            confirmation="CHANNEL",
        )


def test_create_channel_audit_redacts_identifiers():
    db = FakeDb()

    payload = PaymentChannelCreate(
        name="Test Channel",
        purpose="connected",
        access_type="private",
        chat_id=-1009999999999,
        username="private_test_user",
        link=(
            "https://t.me/"
            "+private-test-link"
        ),
        reason="create registry",
        confirmation="CHANNEL",
    )

    row = create_payment_channel(
        db=db,
        owner=make_owner(),
        payload=payload,
    )

    assert row.id == 99
    assert (
        row.status
        == PaymentChannelStatus.UNKNOWN
    )

    audits = [
        item
        for item in db.added
        if isinstance(
            item,
            AuditLog,
        )
    ]

    assert len(audits) == 1

    audit_text = str(
        audits[0].details
    )

    assert (
        "private_test_user"
        not in audit_text
    )

    assert (
        "private-test-link"
        not in audit_text
    )

    assert (
        "-1009999999999"
        not in audit_text
    )

    assert (
        audits[0].details[
            "telegram_api_called"
        ]
        is False
    )


def test_identifier_change_resets_verification():
    row = make_channel()
    db = FakeDb(row)

    payload = PaymentChannelUpdate(
        name=row.name,
        purpose="connected",
        access_type="private",
        chat_id=row.chat_id,
        username=None,
        link=(
            "https://t.me/"
            "+new-private-link"
        ),
        reason="update invite",
        confirmation="CHANNEL",
    )

    updated, changed = (
        update_payment_channel(
            db=db,
            owner=make_owner(),
            channel=row,
            payload=payload,
        )
    )

    assert "link" in changed

    assert (
        updated.status
        == PaymentChannelStatus.UNKNOWN
    )

    assert (
        updated.last_checked_at
        is None
    )

    audit = next(
        item
        for item in db.added
        if isinstance(
            item,
            AuditLog,
        )
    )

    assert (
        audit.details[
            "verification_reset"
        ]
        is True
    )

    assert (
        "new-private-link"
        not in str(
            audit.details
        )
    )


def test_name_change_preserves_verification():
    row = make_channel()
    previous_check = (
        row.last_checked_at
    )

    db = FakeDb(row)

    payload = PaymentChannelUpdate(
        name="Renamed Channel",
        purpose="connected",
        access_type="private",
        chat_id=row.chat_id,
        username=None,
        link=row.link,
        reason="rename registry",
        confirmation="CHANNEL",
    )

    updated, changed = (
        update_payment_channel(
            db=db,
            owner=make_owner(),
            channel=row,
            payload=payload,
        )
    )

    assert changed == ["name"]

    assert (
        updated.status
        == PaymentChannelStatus.ACTIVE
    )

    assert (
        updated.last_checked_at
        == previous_check
    )


def test_legacy_at_username_does_not_reset_verification():
    row = make_channel()

    row.username = (
        "@legacy_channel_user"
    )

    previous_check = (
        row.last_checked_at
    )

    db = FakeDb(row)

    payload = PaymentChannelUpdate(
        name="Renamed Legacy Channel",
        purpose="connected",
        access_type="private",
        chat_id=row.chat_id,
        username=(
            "@legacy_channel_user"
        ),
        link=row.link,
        reason="rename legacy registry",
        confirmation="CHANNEL",
    )

    updated, changed = (
        update_payment_channel(
            db=db,
            owner=make_owner(),
            channel=row,
            payload=payload,
        )
    )

    assert changed == ["name"]

    assert (
        updated.username
        == "@legacy_channel_user"
    )

    assert (
        updated.status
        == PaymentChannelStatus.ACTIVE
    )

    assert (
        updated.last_checked_at
        == previous_check
    )
