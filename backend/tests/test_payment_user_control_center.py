from datetime import (
    datetime,
    timezone,
)

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import (
    postgresql,
)

from app.api.v1 import (
    audit_logs,
    payment_personal_links,
)
from app.auth.rbac import (
    require_owner,
)
from app.models import (
    AdminRole,
    AdminUser,
    PersonalInviteLink,
)


def make_admin(
    role: AdminRole,
) -> AdminUser:
    return AdminUser(
        id=1,
        username="test-admin",
        password_hash="test",
        role=role,
        is_active=True,
    )


def test_owner_rbac_allows_owner() -> None:
    owner = make_admin(
        AdminRole.OWNER
    )

    assert (
        require_owner(owner)
        is owner
    )


def test_owner_rbac_denies_admin() -> None:
    admin = make_admin(
        AdminRole.ADMIN
    )

    with pytest.raises(
        HTTPException
    ) as exc:
        require_owner(admin)

    assert (
        exc.value.status_code
        == 403
    )


def test_personal_link_user_list(
    monkeypatch,
) -> None:
    now = datetime.now(
        timezone.utc
    )

    row = PersonalInviteLink(
        id=10,
        user_id=123456,
        package_id=2,
        chat_id=-100123456,
        invite_link=(
            "https://t.me/+test-redacted"
        ),
        telegram_name="Test VIP",
        creates_join_request=True,
        is_retired=False,
        retired_reason=None,
        retired_at=None,
        last_used_at=None,
        created_by=1,
        source="payment",
        created_at=now,
        updated_at=now,
    )

    captured = {}

    def fake_get_links(
        db,
        *,
        user_id,
        include_retired,
    ):
        captured["user_id"] = (
            user_id
        )
        captured[
            "include_retired"
        ] = include_retired

        return [row]

    monkeypatch.setattr(
        payment_personal_links,
        "get_personal_links_for_user",
        fake_get_links,
    )

    result = (
        payment_personal_links
        .list_user_personal_links(
            user_id=123456,
            include_retired=True,
            db=object(),
            owner=object(),
        )
    )

    assert (
        captured["user_id"]
        == 123456
    )

    assert (
        captured[
            "include_retired"
        ]
        is True
    )

    assert len(
        result.data
    ) == 1

    assert (
        result.data[0].user_id
        == 123456
    )

    assert (
        result.data[0].package_id
        == 2
    )

    assert (
        result.data[0]
        .creates_join_request
        is True
    )


class _Rows:
    def all(self):
        return []


class _CaptureDb:
    def __init__(self):
        self.query = None

    def scalars(
        self,
        query,
    ):
        self.query = query
        return _Rows()


def test_audit_log_filter_targets_user() -> None:
    db = _CaptureDb()

    result = (
        audit_logs.list_logs(
            user_id=123456,
            limit=50,
            db=db,
            current_admin=object(),
        )
    )

    assert result.data == []
    assert db.query is not None

    sql = str(
        db.query.compile(
            dialect=(
                postgresql.dialect()
            ),
            compile_kwargs={
                "literal_binds":
                    True,
            },
        )
    )

    assert "user_id" in sql
    assert "123456" in sql

    assert (
        "audit_logs.resource_id"
        in sql
    )
