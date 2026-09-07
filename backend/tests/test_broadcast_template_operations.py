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
    BroadcastMediaType,
    BroadcastTemplate,
)
from app.schemas.broadcast_templates import (
    BroadcastTemplateCreate,
    BroadcastTemplateUpdate,
)
from app.services.broadcast_templates_service import (
    create_broadcast_template,
    update_broadcast_template,
)


def make_owner() -> AdminUser:
    return AdminUser(
        id=1,
        username="owner-test",
        password_hash="test",
        role=AdminRole.OWNER,
        is_active=True,
    )


def make_template() -> BroadcastTemplate:
    now = datetime.now(
        timezone.utc
    )

    return BroadcastTemplate(
        id=8,
        name="Legacy Template",
        media_type=(
            BroadcastMediaType.PHOTO
        ),
        file_id="legacy-file-id",
        caption="Legacy caption",
        button_text="Buka",
        button_url=(
            "https://example.com"
        ),
        legacy_created_by=123,
        created_at=now,
        updated_at=now,
    )


class FakeDb:
    def __init__(self):
        self.added = []
        self.commits = 0
        self.rollbacks = 0
        self.refreshes = 0
        self.flushes = 0

    def add(self, row):
        self.added.append(row)

    def flush(self):
        self.flushes += 1

        for row in self.added:
            if (
                isinstance(
                    row,
                    BroadcastTemplate,
                )
                and row.id is None
            ):
                row.id = 99

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def refresh(self, row):
        self.refreshes += 1


def test_broadcast_confirmation_required():
    with pytest.raises(
        ValidationError
    ):
        BroadcastTemplateCreate(
            name="Test",
            media_type="text",
            file_id=None,
            caption="Hello",
            button_text=None,
            button_url=None,
            reason="test",
            confirmation="WRONG",
        )


def test_media_template_requires_file_id():
    with pytest.raises(
        ValidationError
    ):
        BroadcastTemplateCreate(
            name="Photo",
            media_type="photo",
            file_id=None,
            caption="Hello",
            button_text=None,
            button_url=None,
            reason="test",
            confirmation="BROADCAST",
        )


def test_text_template_clears_file_id():
    payload = BroadcastTemplateCreate(
        name="Text",
        media_type="text",
        file_id="should-clear",
        caption="Hello",
        button_text=None,
        button_url=None,
        reason="test",
        confirmation="BROADCAST",
    )

    assert payload.file_id is None


def test_button_pair_required():
    with pytest.raises(
        ValidationError
    ):
        BroadcastTemplateCreate(
            name="Button",
            media_type="text",
            file_id=None,
            caption="Hello",
            button_text="Buka",
            button_url=None,
            reason="test",
            confirmation="BROADCAST",
        )


def test_create_audit_redacts_content():
    db = FakeDb()

    payload = BroadcastTemplateCreate(
        name="Campaign",
        media_type="photo",
        file_id=(
            "private-file-id-value"
        ),
        caption=(
            "private-caption-value"
        ),
        button_text="Buka",
        button_url=(
            "https://example.com/"
            "private-path"
        ),
        reason="create template",
        confirmation="BROADCAST",
    )

    row = create_broadcast_template(
        db=db,
        owner=make_owner(),
        payload=payload,
    )

    assert row.id == 99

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
        "private-file-id-value"
        not in audit_text
    )

    assert (
        "private-caption-value"
        not in audit_text
    )

    assert (
        "private-path"
        not in audit_text
    )

    assert (
        audits[0].details[
            "telegram_api_called"
        ]
        is False
    )


def test_no_change_has_no_audit():
    row = make_template()
    db = FakeDb()

    payload = BroadcastTemplateUpdate(
        name=row.name,
        media_type="photo",
        file_id=row.file_id,
        caption=row.caption,
        button_text=row.button_text,
        button_url=row.button_url,
        reason="no changes",
        confirmation="BROADCAST",
    )

    _, changed = (
        update_broadcast_template(
            db=db,
            owner=make_owner(),
            template=row,
            payload=payload,
        )
    )

    assert changed == []
    assert db.added == []
    assert db.commits == 0
