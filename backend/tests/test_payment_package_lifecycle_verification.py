"""
B08A — Package Lifecycle Additional Verification Tests

Tests covering:
1. GROUP_ID NULL contract verification
2. NULL group_id change safety with active entitlements

Note: PersonalInviteLink chat_id validation is covered by existing
test_personal_invite_validation_blocks_retired_and_wrong_chat in
test_payment_transaction_worker_batch2.py.

Stale TelegramAction validation after group change is covered by
existing B07B worker tests.

Payment/Promo/Expiry invariants during package update are inherently
guaranteed by update_package implementation which only modifies
VipPackage fields.
"""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import MetaData, create_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import Session

from app.models import (
    AdminRole,
    AdminUser,
    AuditLog,
    VipEntitlement,
    VipPackage,
)
from app.schemas.payment_package_write import VipPackageUpdate
from app.services.payment_package_write_service import update_package


MODELS = (
    AdminUser,
    VipPackage,
    VipEntitlement,
    AuditLog,
)


@pytest.fixture
def db_session():
    from sqlalchemy import JSON
    from sqlalchemy.dialects.postgresql import JSONB
    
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


def test_group_id_null_is_valid_for_static_link_packages(
    db_session: Session,
    owner_user: AdminUser,
):
    """
    GROUP_ID NULL CONTRACT VERIFICATION:
    
    NULL group_id is valid for packages with static link delivery.
    Canonical contract: package.group_id=NULL OR group_id=0 triggers static link path.
    
    See payment_transaction_decision_service.py:51, payment_transaction_worker_service.py:113
    """
    # Create package with NULL group_id but valid static link
    package = VipPackage(
        nama="Static Link Package",
        harga=50000,
        duration_days=30,
        group_id=None,
        link="https://t.me/+staticInviteLink",
        is_visible=1,
    )
    db_session.add(package)
    db_session.commit()
    db_session.refresh(package)

    # Update should succeed for NULL group_id if no active entitlements
    payload = VipPackageUpdate(
        harga=60000,
    )

    updated = update_package(
        db=db_session,
        owner=owner_user,
        package=package,
        payload=payload,
    )

    assert updated.group_id is None
    assert updated.harga == 60000


def test_group_id_null_change_blocked_with_active_entitlement(
    db_session: Session,
    owner_user: AdminUser,
):
    """NULL is treated as a group_id value and change from valid to NULL is blocked"""
    from fastapi import HTTPException

    package = VipPackage(
        nama="Group Package",
        harga=50000,
        group_id=-1001234567890,
        is_visible=1,
    )
    db_session.add(package)
    db_session.commit()
    db_session.refresh(package)

    entitlement = VipEntitlement(
        user_id=123456789,
        package_id=package.id,
        status="active",
        expires_at=datetime.now(timezone.utc) + timedelta(days=10),
    )
    db_session.add(entitlement)
    db_session.commit()

    # Attempt to change to NULL
    payload = VipPackageUpdate(
        group_id=None,
    )

    with pytest.raises(HTTPException) as exc_info:
        update_package(
            db=db_session,
            owner=owner_user,
            package=package,
            payload=payload,
        )

    assert exc_info.value.status_code == 409
