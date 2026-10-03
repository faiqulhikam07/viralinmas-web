from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch

import pytest

from app.api.v1.payment import entitlement_data
from app.api.v1.payment_memberships import (
    get_membership,
    restore_membership_preview,
)
from app.models import (
    MemberLink,
    VipEntitlement,
    VipPackage,
)
from app.schemas.payment_membership_write import (
    MembershipRestoreRequest,
)
from app.services.payment_membership_write_service import (
    RestoreBlockedError,
    restore_membership,
)


class ScalarRows:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


def expired_entitlement():
    return VipEntitlement(
        id=11,
        user_id=22,
        package_id=33,
        status="revoked",
        source="transaction",
        expires_at=(
            datetime.now(timezone.utc)
            - timedelta(days=1)
        ),
    )


def inactive_member_link():
    return MemberLink(
        id=44,
        user_id=22,
        package_id=33,
        status="Dihapus",
    )


def vip_package():
    return VipPackage(
        id=33,
        nama="VIP 30 Hari",
        group_id=-100123,
    )


def test_restore_preview_blocks_expired_entitlement():
    entitlement = expired_entitlement()
    db = Mock()
    db.get.side_effect = [
        vip_package(),
        None,
    ]
    db.scalars.side_effect = [
        ScalarRows([entitlement]),
        ScalarRows([inactive_member_link()]),
    ]

    response = restore_membership_preview(
        user_id=22,
        package_id=33,
        db=db,
        owner=Mock(),
    )

    assert not response.data.can_restore
    assert response.data.revoked_entitlement_ids == []
    assert response.data.expired_entitlement_ids == [11]
    assert response.data.expired_entitlements_count == 1
    assert "kedaluwarsa" in response.data.warning


@patch(
    "app.services.payment_membership_write_service."
    "enqueue_membership_action"
)
def test_restore_execution_blocks_expired_entitlement(
    enqueue_membership_action,
):
    entitlement = expired_entitlement()
    db = Mock()
    db.get.return_value = vip_package()
    db.scalar.return_value = None
    db.scalars.side_effect = [
        ScalarRows([entitlement]),
        ScalarRows([inactive_member_link()]),
    ]

    with pytest.raises(
        RestoreBlockedError,
        match="kedaluwarsa",
    ):
        restore_membership(
            db=db,
            owner=Mock(id=1),
            user_id=22,
            package_id=33,
            payload=MembershipRestoreRequest(
                confirmation="RESTORE",
                reason="Perbaiki membership",
                owner_password="service-level-placeholder",
            ),
        )

    assert entitlement.status == "revoked"
    enqueue_membership_action.assert_not_called()
    db.commit.assert_not_called()
    db.rollback.assert_called_once()


@pytest.mark.parametrize(
    "expires_at",
    [
        None,
        datetime.now(timezone.utc)
        + timedelta(days=1),
    ],
)
@patch(
    "app.services.payment_membership_write_service."
    "enqueue_membership_action"
)
def test_restore_execution_preserves_valid_expiry(
    enqueue_membership_action,
    expires_at,
):
    entitlement = VipEntitlement(
        id=11,
        user_id=22,
        package_id=33,
        status="revoked",
        source="transaction",
        expires_at=expires_at,
    )
    db = Mock()
    db.get.return_value = vip_package()
    db.scalar.return_value = None
    db.scalars.side_effect = [
        ScalarRows([entitlement]),
        ScalarRows([]),
    ]
    enqueue_membership_action.return_value = Mock(
        id=55,
        status="planned",
    )

    result = restore_membership(
        db=db,
        owner=Mock(id=1),
        user_id=22,
        package_id=33,
        payload=MembershipRestoreRequest(
            confirmation="RESTORE",
            reason="Perbaiki membership",
            owner_password="service-level-placeholder",
        ),
    )

    assert entitlement.status == "active"
    assert entitlement.expires_at == expires_at
    assert result["entitlement_ids"] == [11]
    enqueue_membership_action.assert_called_once()
    db.commit.assert_called_once()


def test_membership_detail_exposes_effective_expiry_state():
    expires_at = (
        datetime.now(timezone.utc)
        - timedelta(days=1)
    )
    entitlement = VipEntitlement(
        id=11,
        user_id=22,
        package_id=33,
        status="active",
        source="transaction",
        expires_at=expires_at,
    )
    db = Mock()
    db.get.return_value = None
    db.scalars.side_effect = [
        ScalarRows([entitlement]),
        ScalarRows([]),
        ScalarRows([vip_package()]),
    ]

    response = get_membership(
        user_id=22,
        db=db,
        owner=Mock(),
    )

    item = response.data.entitlements[0]

    assert response.data.entitlements_active == 0
    assert item.status == "active"
    assert item.expires_at == expires_at
    assert not item.is_active
    assert item.is_expired


def test_entitlement_list_data_exposes_effective_state():
    entitlement = expired_entitlement()
    entitlement.status = "active"

    item = entitlement_data(entitlement)

    assert item.status == "active"
    assert not item.is_active
    assert item.is_expired
