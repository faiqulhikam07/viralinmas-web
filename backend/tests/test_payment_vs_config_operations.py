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
    PaymentVsConfig,
)
from app.schemas.payment_vs_config import (
    PaymentVsConfigUpdateRequest,
)
from app.services.payment_vs_config_service import (
    PaymentVsConfigNotFoundError,
    get_payment_vs_config,
    serialize_payment_vs_config,
    update_payment_vs_config,
)


def make_owner() -> AdminUser:
    return AdminUser(
        id=1,
        username="owner-test",
        password_hash="test",
        role=AdminRole.OWNER,
        is_active=True,
    )


def make_config() -> PaymentVsConfig:
    now = datetime.now(
        timezone.utc
    )

    return PaymentVsConfig(
        legacy_admin_id=123,
        caption="Legacy caption",
        image_file_id="legacy-image",
        prices=[
            {
                "label": "A",
                "price": 10000,
            }
        ],
        legacy_updated_at=now,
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

    def get(
        self,
        model,
        key,
    ):
        return self.row

    def add(
        self,
        row,
    ):
        self.added.append(row)

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def refresh(
        self,
        row,
    ):
        self.refreshes += 1


def test_vcs_confirmation_required():
    with pytest.raises(
        ValidationError
    ):
        PaymentVsConfigUpdateRequest(
            caption="Test",
            image_file_id="img",
            prices=[],
            reason="test update",
            confirmation="WRONG",
        )


def test_vcs_reason_trims_and_validates():
    payload = (
        PaymentVsConfigUpdateRequest(
            caption=" Test ",
            image_file_id=" img ",
            prices=[],
            reason=" update config ",
            confirmation="vcs",
        )
    )

    assert payload.caption == "Test"
    assert (
        payload.image_file_id
        == "img"
    )
    assert (
        payload.reason
        == "update config"
    )
    assert (
        payload.confirmation
        == "VCS"
    )


def test_vs_serializer_preserves_prices():
    data = (
        serialize_payment_vs_config(
            make_config()
        )
    )

    assert (
        data.legacy_admin_id
        == 123
    )

    assert (
        data.prices[0]["price"]
        == 10000
    )


def test_vs_update_audit_redacts_values():
    row = make_config()
    db = FakeDb(row)

    payload = (
        PaymentVsConfigUpdateRequest(
            caption=(
                "private-new-caption"
            ),
            image_file_id=(
                "private-new-image"
            ),
            prices=[
                {
                    "private_price":
                        99999,
                }
            ],
            reason="update config",
            confirmation="VCS",
        )
    )

    updated, changed = (
        update_payment_vs_config(
            db=db,
            owner=make_owner(),
            config=row,
            payload=payload,
        )
    )

    assert set(changed) == {
        "caption",
        "image_file_id",
        "prices",
    }

    assert db.commits == 1

    audit = next(
        item
        for item in db.added
        if isinstance(
            item,
            AuditLog,
        )
    )

    audit_text = str(
        audit.details
    )

    assert (
        "private-new-caption"
        not in audit_text
    )

    assert (
        "private-new-image"
        not in audit_text
    )

    assert (
        "99999"
        not in audit_text
    )

    assert (
        audit.details[
            "telegram_api_called"
        ]
        is False
    )

    assert (
        updated.caption
        == "private-new-caption"
    )


def test_vs_noop_has_no_audit():
    row = make_config()
    db = FakeDb(row)

    payload = (
        PaymentVsConfigUpdateRequest(
            caption=row.caption,
            image_file_id=(
                row.image_file_id
            ),
            prices=row.prices,
            reason="no changes",
            confirmation="VCS",
        )
    )

    _, changed = (
        update_payment_vs_config(
            db=db,
            owner=make_owner(),
            config=row,
            payload=payload,
        )
    )

    assert changed == []
    assert db.added == []
    assert db.commits == 0


def test_vs_missing_config_rejected():
    db = FakeDb(None)

    with pytest.raises(
        PaymentVsConfigNotFoundError
    ):
        get_payment_vs_config(
            db,
            999,
        )
