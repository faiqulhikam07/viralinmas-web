"""
B08A — Safe Package Update / Group Target Guard

Tests package lifecycle safety:
- group_id change with active entitlements → 409
- group_id change without active entitlements → allowed
- same group_id → not treated as transition
- visibility changes → do not revoke existing entitlement
- ordinary metadata updates → continue working
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from sqlalchemy import Integer, JSON, MetaData, create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.models import (
    AdminRole,
    AdminUser,
    AuditLog,
    PaymentChannel,
    PaymentTransaction,
    TransactionItem,
    VipEntitlement,
    VipPackage,
)
from app.schemas.payment_package_write import VipPackageUpdate
from app.services.payment_package_write_service import update_package


# update_package queries transactions/transaction_items for the B08C
# non-terminal drift guard; both tables must exist in the isolated DB.
MODELS = (
    AdminUser,
    VipPackage,
    VipEntitlement,
    AuditLog,
    PaymentChannel,
    PaymentTransaction,
    TransactionItem,
)


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    metadata = MetaData()
    for model in MODELS:
        table = model.__table__.to_metadata(metadata)
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
    metadata.create_all(engine)
    
    db = Session(engine, expire_on_commit=False)
    yield db
    db.close()


@pytest.fixture
def owner_user(db_session: Session) -> AdminUser:
    owner = AdminUser(
        id=1,
        username="test_owner",
        password_hash="dummy_hash",
        role=AdminRole.OWNER,
        is_active=True,
    )
    db_session.add(owner)
    db_session.commit()
    db_session.refresh(owner)
    return owner


@pytest.fixture
def base_package(db_session: Session) -> VipPackage:
    package = VipPackage(
        nama="Test Package",
        harga=50000,
        duration_days=30,
        group_id=-1001234567890,
        link="https://t.me/testgroup",
        is_visible=1,
    )
    db_session.add(package)
    db_session.commit()
    db_session.refresh(package)
    return package


def test_update_normal_metadata_allowed(
    db_session: Session,
    owner_user: AdminUser,
    base_package: VipPackage,
):
    """A. Owner can update normal metadata"""
    payload = VipPackageUpdate(
        nama="Updated Package Name",
        harga=75000,
        duration_days=60,
        link="https://t.me/updatedgroup",
        caption="New caption",
    )

    updated = update_package(
        db=db_session,
        owner=owner_user,
        package=base_package,
        payload=payload,
    )

    assert updated.nama == "Updated Package Name"
    assert updated.harga == 75000
    assert updated.duration_days == 60
    assert updated.link == "https://t.me/updatedgroup"
    assert updated.caption == "New caption"
    assert updated.group_id == -1001234567890  # unchanged


def test_same_group_id_allowed(
    db_session: Session,
    owner_user: AdminUser,
    base_package: VipPackage,
):
    """D. Same group_id is allowed and not treated as destructive transition"""
    # Create active entitlement first
    entitlement = VipEntitlement(
        user_id=123456789,
        package_id=base_package.id,
        status="active",
        expires_at=datetime.now(timezone.utc) + timedelta(days=10),
    )
    db_session.add(entitlement)
    db_session.commit()

    # Update with same group_id should succeed
    payload = VipPackageUpdate(
        group_id=-1001234567890,  # same as current
        nama="Updated Name",
    )

    updated = update_package(
        db=db_session,
        owner=owner_user,
        package=base_package,
        payload=payload,
    )

    assert updated.group_id == -1001234567890
    assert updated.nama == "Updated Name"


def test_group_id_change_with_active_entitlement_rejected(
    db_session: Session,
    owner_user: AdminUser,
    base_package: VipPackage,
):
    """F. group_id change with active non-expired entitlement → 409"""
    # Create active entitlement
    entitlement = VipEntitlement(
        user_id=123456789,
        package_id=base_package.id,
        status="active",
        expires_at=datetime.now(timezone.utc) + timedelta(days=10),
    )
    db_session.add(entitlement)
    db_session.commit()

    # Attempt to change group_id
    payload = VipPackageUpdate(
        group_id=-1009876543210,  # different group
    )

    with pytest.raises(HTTPException) as exc_info:
        update_package(
            db=db_session,
            owner=owner_user,
            package=base_package,
            payload=payload,
        )

    assert exc_info.value.status_code == 409
    assert "member aktif" in exc_info.value.detail.lower()

    # Verify package unchanged
    db_session.refresh(base_package)
    assert base_package.group_id == -1001234567890


def test_group_id_change_with_expired_entitlement_allowed(
    db_session: Session,
    owner_user: AdminUser,
    base_package: VipPackage,
):
    """G. group_id change with expired entitlement only → allowed"""
    # Create expired entitlement
    entitlement = VipEntitlement(
        user_id=123456789,
        package_id=base_package.id,
        status="active",
        expires_at=datetime.now(timezone.utc) - timedelta(days=5),
    )
    db_session.add(entitlement)
    db_session.commit()

    # Attempt to change group_id
    payload = VipPackageUpdate(
        group_id=-1009876543210,
    )

    updated = update_package(
        db=db_session,
        owner=owner_user,
        package=base_package,
        payload=payload,
    )

    assert updated.group_id == -1009876543210


def test_group_id_change_with_no_entitlement_allowed(
    db_session: Session,
    owner_user: AdminUser,
    base_package: VipPackage,
):
    """H. group_id change with no entitlement → allowed"""
    # No entitlements exist
    payload = VipPackageUpdate(
        group_id=-1009876543210,
    )

    updated = update_package(
        db=db_session,
        owner=owner_user,
        package=base_package,
        payload=payload,
    )

    assert updated.group_id == -1009876543210


def test_blocked_group_id_change_leaves_package_unchanged(
    db_session: Session,
    owner_user: AdminUser,
    base_package: VipPackage,
):
    """I. Blocked group_id change leaves package unchanged"""
    # Create active entitlement
    entitlement = VipEntitlement(
        user_id=123456789,
        package_id=base_package.id,
        status="active",
        expires_at=datetime.now(timezone.utc) + timedelta(days=10),
    )
    db_session.add(entitlement)
    db_session.commit()

    original_group_id = base_package.group_id
    original_nama = base_package.nama

    # Attempt to change both group_id and nama
    payload = VipPackageUpdate(
        group_id=-1009876543210,
        nama="Should Not Be Applied",
    )

    with pytest.raises(HTTPException):
        update_package(
            db=db_session,
            owner=owner_user,
            package=base_package,
            payload=payload,
        )

    # Verify nothing changed
    db_session.refresh(base_package)
    assert base_package.group_id == original_group_id
    assert base_package.nama == original_nama


def test_visibility_patch_rejected_entitlement_unchanged(
    db_session: Session,
    owner_user: AdminUser,
    base_package: VipPackage,
):
    """B14-V1: generic PATCH is_visible is rejected; entitlement unchanged."""
    from app.services.payment_package_write_service import set_package_retired
    from app.schemas.payment_package_write import VipPackageLifecycleUpdate

    entitlement = VipEntitlement(
        user_id=123456789,
        package_id=base_package.id,
        status="active",
        expires_at=datetime.now(timezone.utc) + timedelta(days=10),
    )
    db_session.add(entitlement)
    db_session.commit()
    db_session.refresh(entitlement)

    original_status = entitlement.status
    original_expires_at = entitlement.expires_at

    with pytest.raises(HTTPException) as exc:
        update_package(
            db=db_session,
            owner=owner_user,
            package=base_package,
            payload=VipPackageUpdate(is_visible=0),
        )
    assert exc.value.status_code == 409
    db_session.rollback()

    updated, changed = set_package_retired(
        db_session,
        owner_user,
        db_session.get(VipPackage, base_package.id),
        VipPackageLifecycleUpdate(
            retired=True,
            reason="B14 lifecycle test",
            confirmation="RETIRE",
        ),
    )
    assert changed is True
    assert updated.is_visible == 0

    db_session.refresh(entitlement)
    assert entitlement.status == original_status
    entitlement_expires = entitlement.expires_at
    if original_expires_at.tzinfo is not None and entitlement_expires is not None and entitlement_expires.tzinfo is None:
        entitlement_expires = entitlement_expires.replace(tzinfo=timezone.utc)
        assert abs((entitlement_expires - original_expires_at).total_seconds()) < 1
    else:
        assert entitlement_expires == original_expires_at


def test_group_id_change_with_revoked_entitlement_allowed(
    db_session: Session,
    owner_user: AdminUser,
    base_package: VipPackage,
):
    """G variant: revoked entitlement does not block group_id change"""
    # Create revoked entitlement with future expires_at
    entitlement = VipEntitlement(
        user_id=123456789,
        package_id=base_package.id,
        status="revoked",
        expires_at=datetime.now(timezone.utc) + timedelta(days=10),
    )
    db_session.add(entitlement)
    db_session.commit()

    # Attempt to change group_id
    payload = VipPackageUpdate(
        group_id=-1009876543210,
    )

    updated = update_package(
        db=db_session,
        owner=owner_user,
        package=base_package,
        payload=payload,
    )

    assert updated.group_id == -1009876543210


def test_group_id_change_with_lifetime_entitlement_rejected(
    db_session: Session,
    owner_user: AdminUser,
    base_package: VipPackage,
):
    """F variant: lifetime entitlement (expires_at=NULL) blocks group_id change"""
    # Create lifetime entitlement
    entitlement = VipEntitlement(
        user_id=123456789,
        package_id=base_package.id,
        status="active",
        expires_at=None,  # lifetime
    )
    db_session.add(entitlement)
    db_session.commit()

    # Attempt to change group_id
    payload = VipPackageUpdate(
        group_id=-1009876543210,
    )

    with pytest.raises(HTTPException) as exc_info:
        update_package(
            db=db_session,
            owner=owner_user,
            package=base_package,
            payload=payload,
        )

    assert exc_info.value.status_code == 409


def test_group_id_null_change_with_active_entitlement_rejected(
    db_session: Session,
    owner_user: AdminUser,
    base_package: VipPackage,
):
    """E variant: changing to null group_id with active entitlement → 409"""
    # Create active entitlement
    entitlement = VipEntitlement(
        user_id=123456789,
        package_id=base_package.id,
        status="active",
        expires_at=datetime.now(timezone.utc) + timedelta(days=10),
    )
    db_session.add(entitlement)
    db_session.commit()

    # Attempt to change group_id to null
    payload = VipPackageUpdate(
        group_id=None,
    )

    with pytest.raises(HTTPException) as exc_info:
        update_package(
            db=db_session,
            owner=owner_user,
            package=base_package,
            payload=payload,
        )

    assert exc_info.value.status_code == 409
