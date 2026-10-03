"""B14 — package retire/reactivate lifecycle under V1 hard-delete-disabled policy."""

import pytest
from fastapi import HTTPException
from sqlalchemy import JSON, MetaData, create_engine, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.models import (
    AdminRole,
    AdminUser,
    AuditLog,
    BroadcastJob,
    ManualClaim,
    MemberLink,
    PaymentTransaction,
    PersonalInviteLink,
    TelegramAction,
    TransactionItem,
    VipEntitlement,
    VipPackage,
)
from app.schemas.payment_package_write import (
    VipPackageDeleteRequest,
    VipPackageLifecycleUpdate,
    VipPackageUpdate,
)
from app.services.payment_manual_operations_service import (
    PaymentManualOperationConflictError,
    create_manual_sale,
)
from app.schemas.payment_manual_operations import ManualSaleRequest
from app.models import PaymentUser
from app.services.payment_package_write_service import (
    HARD_DELETE_DISABLED_MESSAGE,
    PackageHardDeleteDisabledError,
    PackageLifecycleConflictError,
    delete_package,
    load_package_for_update,
    package_is_retired,
    set_package_retired,
    update_package,
)


MODELS = (
    AdminUser,
    AuditLog,
    BroadcastJob,
    ManualClaim,
    MemberLink,
    PaymentTransaction,
    PaymentUser,
    PersonalInviteLink,
    TelegramAction,
    TransactionItem,
    VipEntitlement,
    VipPackage,
)


@pytest.fixture
def db():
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
                if column.server_default is not None:
                    column.server_default = None
            elif column.primary_key and column.type.__class__.__name__ == "BigInteger":
                from sqlalchemy import Integer as SaInteger
                column.type = SaInteger()
    metadata.create_all(engine)
    session = Session(engine, expire_on_commit=False)
    yield session
    session.close()


@pytest.fixture
def owner(db: Session) -> AdminUser:
    row = AdminUser(
        id=1,
        username="b14-owner",
        password_hash="dummy",
        role=AdminRole.OWNER,
        is_active=True,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@pytest.fixture
def package(db: Session) -> VipPackage:
    row = VipPackage(
        nama="B14 Package",
        harga=50000,
        duration_days=30,
        group_id=-1001111111111,
        link="https://t.me/b14package",
        is_visible=1,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def lifecycle_payload(retired: bool) -> VipPackageLifecycleUpdate:
    return VipPackageLifecycleUpdate(
        retired=retired,
        reason="B14 lifecycle test",
        confirmation="RETIRE",
    )


def delete_payload() -> VipPackageDeleteRequest:
    return VipPackageDeleteRequest(
        reason="B14 delete test",
        confirmation="HAPUS",
    )


def audit_count(db: Session, action: str) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(AuditLog)
            .where(AuditLog.action == action)
        )
        or 0
    )


def test_retire_success(db: Session, owner: AdminUser, package: VipPackage):
    updated, changed = set_package_retired(
        db, owner, package, lifecycle_payload(True)
    )
    assert changed is True
    assert package_is_retired(updated) is True
    assert updated.is_visible == 0
    assert audit_count(db, "payment.package.retire") == 1


def test_repeated_retire_idempotent(
    db: Session, owner: AdminUser, package: VipPackage
):
    set_package_retired(db, owner, package, lifecycle_payload(True))
    updated, changed = set_package_retired(
        db, owner, package, lifecycle_payload(True)
    )
    assert changed is False
    assert audit_count(db, "payment.package.retire") == 1


def test_retire_with_in_flight_transaction_still_succeeds(
    db: Session, owner: AdminUser, package: VipPackage
):
    tx = PaymentTransaction(
        user_id=123,
        package_type="single",
        package_label=package.nama,
        harga_bayar=50000,
        status="pending",
        transaction_code="B14-TRX-1",
        source="manual_owner",
    )
    db.add(tx)
    db.flush()
    db.add(
        TransactionItem(
            transaction_code="B14-TRX-1",
            package_id=int(package.id),
            package_name_snapshot=str(package.nama),
            package_price_snapshot=50000,
        )
    )
    db.commit()

    updated, changed = set_package_retired(
        db, owner, package, lifecycle_payload(True)
    )
    assert changed is True
    assert package_is_retired(updated) is True


def test_future_acquisition_after_retire_blocked(
    db: Session, owner: AdminUser, package: VipPackage
):
    set_package_retired(db, owner, package, lifecycle_payload(True))
    db.add(
        PaymentUser(
            user_id=4242,
            first_name="B14",
            username="b14buyer",
        )
    )
    db.commit()
    with pytest.raises(PaymentManualOperationConflictError):
        create_manual_sale(
            db=db,
            owner=owner,
            payload=ManualSaleRequest(
                request_id="b14-after-retire-1",
                user_id=4242,
                package_id=int(package.id),
                amount=50000,
                owner_password="service-level-placeholder",
            ),
        )


def test_generic_patch_visibility_bypass_rejected(
    db: Session, owner: AdminUser, package: VipPackage
):
    with pytest.raises(HTTPException) as exc:
        update_package(
            db=db,
            owner=owner,
            package=package,
            payload=VipPackageUpdate(is_visible=0),
        )
    assert exc.value.status_code == 409
    db.rollback()
    fresh = db.get(VipPackage, package.id)
    assert fresh is not None
    assert int(fresh.is_visible or 0) == 1


def test_reactivate_malformed_package_rejected(
    db: Session, owner: AdminUser, package: VipPackage
):
    package.nama = "   "
    package.group_id = None
    package.link = None
    db.commit()
    set_package_retired(db, owner, package, lifecycle_payload(True))
    with pytest.raises(PackageLifecycleConflictError):
        set_package_retired(db, owner, package, lifecycle_payload(False))
    db.rollback()
    assert package_is_retired(db.get(VipPackage, package.id)) is True


def test_reactivate_valid_package_succeeds(
    db: Session, owner: AdminUser, package: VipPackage
):
    set_package_retired(db, owner, package, lifecycle_payload(True))
    updated, changed = set_package_retired(
        db, owner, package, lifecycle_payload(False)
    )
    assert changed is True
    assert package_is_retired(updated) is False
    assert updated.is_visible == 1
    assert audit_count(db, "payment.package.reactivate") == 1


def test_delete_always_409_history_intact(
    db: Session, owner: AdminUser, package: VipPackage
):
    db.add(
        TransactionItem(
            transaction_code="B14-DEL-1",
            package_id=int(package.id),
            package_name_snapshot="B14 Package",
            package_price_snapshot=50000,
        )
    )
    db.commit()

    with pytest.raises(PackageHardDeleteDisabledError) as exc:
        delete_package(db, owner, package, delete_payload())
    assert HARD_DELETE_DISABLED_MESSAGE in str(exc.value)
    db.rollback()
    assert db.get(VipPackage, package.id) is not None
    assert (
        db.scalar(
            select(func.count())
            .select_from(TransactionItem)
            .where(TransactionItem.package_id == package.id)
        )
        == 1
    )


def test_delete_unused_package_still_409(
    db: Session, owner: AdminUser, package: VipPackage
):
    package_id = int(package.id)
    with pytest.raises(PackageHardDeleteDisabledError):
        delete_package(db, owner, package, delete_payload())
    db.rollback()
    assert db.get(VipPackage, package_id) is not None
    assert audit_count(db, "payment.package.delete") == 0


def test_row_locking_loader(db: Session, package: VipPackage):
    loaded = load_package_for_update(db, int(package.id))
    assert int(loaded.id) == int(package.id)


def test_lifecycle_confirmation_literal_required():
    with pytest.raises(Exception):
        VipPackageLifecycleUpdate(
            retired=True,
            reason="B14 lifecycle test",
            confirmation="WRONG",
        )


def test_delete_confirmation_literal_required():
    with pytest.raises(Exception):
        VipPackageDeleteRequest(
            reason="B14 delete test",
            confirmation="DELETE",
        )


def test_active_entitlement_does_not_block_retire_history_preserved(
    db: Session, owner: AdminUser, package: VipPackage
):
    from datetime import datetime, timedelta, timezone

    db.add(
        VipEntitlement(
            user_id=444,
            package_id=int(package.id),
            status="active",
            expires_at=datetime.now(timezone.utc) + timedelta(days=30),
        )
    )
    db.commit()
    updated, changed = set_package_retired(
        db, owner, package, lifecycle_payload(True)
    )
    assert changed is True
    assert package_is_retired(updated) is True
    db.refresh(package)
    assert package_is_retired(package) is True


def test_update_group_id_still_guarded_with_active_entitlement(
    db: Session, owner: AdminUser, package: VipPackage
):
    from datetime import datetime, timedelta, timezone

    db.add(
        VipEntitlement(
            user_id=555,
            package_id=int(package.id),
            status="active",
            expires_at=datetime.now(timezone.utc) + timedelta(days=30),
        )
    )
    db.commit()

    with pytest.raises(HTTPException) as exc:
        update_package(
            db=db,
            owner=owner,
            package=package,
            payload=VipPackageUpdate(group_id=-1009999999999),
        )
    assert exc.value.status_code == 409
