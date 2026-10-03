"""
B08B — VipPackage Purchase Availability Tests

Tests canonical purchase availability rules:
- is_visible contract
- direct package-ID bypass protection
- delivery configuration validation
- static-link vs Telegram package contracts
- existing transaction safety
"""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import Integer, JSON, MetaData, create_engine, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from fastapi import HTTPException

from app.models import (
    AdminRole,
    AdminUser,
    AuditLog,
    ManualClaim,
    PaymentChannel,
    PaymentTransaction,
    PaymentUser,
    TelegramAction,
    TransactionItem,
    VipEntitlement,
    VipPackage,
)
from app.schemas.payment_manual_operations import (
    ManualClaimCreateRequest,
    ManualSaleRequest,
)
from app.schemas.payment_package_write import VipPackageUpdate
from app.services.payment_manual_operations_service import (
    PaymentManualOperationConflictError,
    PaymentManualOperationNotFoundError,
    create_manual_claim,
    create_manual_sale,
)
from app.services.payment_package_write_service import update_package


MODELS = (
    AdminUser,
    AuditLog,
    ManualClaim,
    PaymentChannel,
    PaymentUser,
    PaymentTransaction,
    TelegramAction,
    TransactionItem,
    VipEntitlement,
    VipPackage,
)


@pytest.fixture
def b08b_db():
    """Isolated in-memory database for B08B tests."""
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
                column.type = Integer()
    metadata.create_all(engine)
    
    with Session(engine, expire_on_commit=False) as db:
        owner = AdminUser(
            id=7,
            username="b08b-owner",
            password_hash="fake",
            role=AdminRole.OWNER,
            is_active=True,
        )
        db.add(owner)
        db.commit()
        yield SimpleNamespace(db=db, owner=owner)
        db.rollback()
        engine.dispose()


def test_visible_package_with_valid_delivery_can_be_purchased(b08b_db):
    """B08B: Visible package with valid delivery configuration can enter purchase path."""
    db = b08b_db.db
    owner = b08b_db.owner
    
    package = VipPackage(
        nama="Test Visible Package",
        harga=50000,
        duration_days=30,
        group_id=-1001234567890,
        is_visible=1,
    )
    db.add(package)
    db.commit()
    
    user = PaymentUser(user_id=123456, first_name="Test")
    db.add(user)
    db.commit()
    
    result = create_manual_sale(
        db=db,
        owner=owner,
        payload=ManualSaleRequest(
            request_id="test-visible-purchase",
            user_id=123456,
            package_id=package.id,
            amount=50000,
            owner_password="service-level-placeholder",
        ),
    )
    
    assert result.transaction is not None
    assert result.transaction.package_label == "Test Visible Package"
    assert result.transaction.status == "pending"


def test_hidden_package_cannot_start_new_purchase(b08b_db):
    """B08B: Hidden package (is_visible=0) cannot start new purchase."""
    db = b08b_db.db
    owner = b08b_db.owner
    
    package = VipPackage(
        nama="Hidden Package",
        harga=50000,
        duration_days=30,
        group_id=-1001234567890,
        is_visible=0,
    )
    db.add(package)
    db.commit()
    
    user = PaymentUser(user_id=123456, first_name="Test")
    db.add(user)
    db.commit()
    
    with pytest.raises(PaymentManualOperationConflictError) as exc_info:
        create_manual_sale(
            db=db,
            owner=owner,
            payload=ManualSaleRequest(
                request_id="test-hidden-bypass",
                user_id=123456,
                package_id=package.id,
                amount=50000,
                owner_password="service-level-placeholder",
            ),
        )
    
    assert "tidak tersedia untuk purchase baru" in str(exc_info.value)
    assert "tersembunyi" in str(exc_info.value)


def test_direct_hidden_package_id_cannot_bypass_visibility(b08b_db):
    """B08B: Direct package ID cannot bypass visibility rule."""
    db = b08b_db.db
    owner = b08b_db.owner
    
    package = VipPackage(
        nama="Hidden Package Direct",
        harga=100000,
        duration_days=60,
        group_id=-1001234567890,
        is_visible=0,
    )
    db.add(package)
    db.commit()
    
    user = PaymentUser(user_id=789012, first_name="Test")
    db.add(user)
    db.commit()
    
    with pytest.raises(PaymentManualOperationConflictError) as exc_info:
        create_manual_sale(
            db=db,
            owner=owner,
            payload=ManualSaleRequest(
                request_id="test-direct-bypass",
                user_id=789012,
                package_id=package.id,
                amount=100000,
                owner_password="service-level-placeholder",
            ),
        )
    
    assert "tidak tersedia untuk purchase baru" in str(exc_info.value)


def test_static_link_package_with_valid_link_works(b08b_db):
    """B08B: Static-link package with NULL/0 group_id and valid link works."""
    db = b08b_db.db
    owner = b08b_db.owner
    
    package = VipPackage(
        nama="Static Link Package",
        harga=75000,
        duration_days=30,
        group_id=None,
        link="https://t.me/+validStaticLink123",
        is_visible=1,
    )
    db.add(package)
    db.commit()
    
    user = PaymentUser(user_id=345678, first_name="Test")
    db.add(user)
    db.commit()
    
    result = create_manual_sale(
        db=db,
        owner=owner,
        payload=ManualSaleRequest(
            request_id="test-static-link",
            user_id=345678,
            package_id=package.id,
            amount=75000,
            owner_password="service-level-placeholder",
        ),
    )
    
    assert result.transaction is not None
    assert result.transaction.package_label == "Static Link Package"


def test_static_link_package_with_zero_group_id_and_valid_link_works(b08b_db):
    """B08B: Static-link package with group_id=0 and valid link works."""
    db = b08b_db.db
    owner = b08b_db.owner
    
    package = VipPackage(
        nama="Static Link Zero Group",
        harga=75000,
        duration_days=30,
        group_id=0,
        link="https://t.me/+anotherValidLink",
        is_visible=1,
    )
    db.add(package)
    db.commit()
    
    user = PaymentUser(user_id=456789, first_name="Test")
    db.add(user)
    db.commit()
    
    result = create_manual_sale(
        db=db,
        owner=owner,
        payload=ManualSaleRequest(
            request_id="test-static-zero-group",
            user_id=456789,
            package_id=package.id,
            amount=75000,
            owner_password="service-level-placeholder",
        ),
    )
    
    assert result.transaction is not None


def test_package_without_usable_link_is_rejected(b08b_db):
    """B08B: Package without valid delivery configuration fails before approval."""
    db = b08b_db.db
    owner = b08b_db.owner
    
    package = VipPackage(
        nama="No Delivery Package",
        harga=50000,
        duration_days=30,
        group_id=None,
        link=None,
        is_visible=1,
    )
    db.add(package)
    db.commit()
    
    user = PaymentUser(user_id=567890, first_name="Test")
    db.add(user)
    db.commit()
    
    with pytest.raises(PaymentManualOperationConflictError) as exc_info:
        create_manual_sale(
            db=db,
            owner=owner,
            payload=ManualSaleRequest(
                request_id="test-no-delivery",
                user_id=567890,
                package_id=package.id,
                amount=50000,
                owner_password="service-level-placeholder",
            ),
        )
    
    assert "tidak memiliki delivery configuration yang valid" in str(exc_info.value)


def test_package_with_blank_link_and_no_group_is_rejected(b08b_db):
    """B08B: Package with blank link and no group_id is rejected."""
    db = b08b_db.db
    owner = b08b_db.owner
    
    package = VipPackage(
        nama="Blank Link Package",
        harga=50000,
        duration_days=30,
        group_id=0,
        link="   ",
        is_visible=1,
    )
    db.add(package)
    db.commit()
    
    user = PaymentUser(user_id=678901, first_name="Test")
    db.add(user)
    db.commit()
    
    with pytest.raises(PaymentManualOperationConflictError) as exc_info:
        create_manual_sale(
            db=db,
            owner=owner,
            payload=ManualSaleRequest(
                request_id="test-blank-link",
                user_id=678901,
                package_id=package.id,
                amount=50000,
                owner_password="service-level-placeholder",
            ),
        )
    
    assert "tidak memiliki delivery configuration yang valid" in str(exc_info.value)


def test_telegram_package_with_valid_group_preserves_existing_path(b08b_db):
    """B08B: Telegram package with valid group_id preserves existing purchase path."""
    db = b08b_db.db
    owner = b08b_db.owner
    
    package = VipPackage(
        nama="Telegram Group Package",
        harga=100000,
        duration_days=60,
        group_id=-1002345678901,
        link=None,
        is_visible=1,
    )
    db.add(package)
    db.commit()
    
    user = PaymentUser(user_id=234567, first_name="Test")
    db.add(user)
    db.commit()
    
    result = create_manual_sale(
        db=db,
        owner=owner,
        payload=ManualSaleRequest(
            request_id="test-telegram-group",
            user_id=234567,
            package_id=package.id,
            amount=100000,
            owner_password="service-level-placeholder",
        ),
    )
    
    assert result.transaction is not None
    assert result.transaction.package_label == "Telegram Group Package"


def test_hidden_package_blocks_manual_claim_creation(b08b_db):
    """B08B: Hidden package cannot be used for manual claim creation."""
    db = b08b_db.db
    owner = b08b_db.owner

    package = VipPackage(
        nama="Hidden Claim Package",
        harga=50000,
        duration_days=30,
        group_id=-1001234567890,
        is_visible=0,
    )
    db.add(package)
    db.commit()

    with pytest.raises(PaymentManualOperationConflictError) as exc_info:
        create_manual_claim(
            db=db,
            owner=owner,
            payload=ManualClaimCreateRequest(
                request_id="test-hidden-claim",
                package_id=package.id,
                amount=50000,
                owner_password="service-level-placeholder",
            ),
        )

    assert "tidak tersedia untuk purchase baru" in str(exc_info.value)


def test_owner_can_update_hidden_package_properties(b08b_db):
    """B14-V1: Owner manages hidden package via lifecycle; PATCH visibility rejected."""
    from app.schemas.payment_package_write import VipPackageLifecycleUpdate
    from app.services.payment_package_write_service import set_package_retired

    db = b08b_db.db
    owner = b08b_db.owner

    package = VipPackage(
        nama="Manageable Hidden",
        harga=50000,
        duration_days=30,
        group_id=-1001234567890,
        is_visible=0,
    )
    db.add(package)
    db.commit()
    db.refresh(package)

    assert package.is_visible == 0

    with pytest.raises(HTTPException) as exc:
        update_package(
            db=db,
            owner=owner,
            package=package,
            payload=VipPackageUpdate(is_visible=1),
        )
    assert exc.value.status_code == 409
    db.rollback()

    updated, changed = set_package_retired(
        db, owner, package,
        VipPackageLifecycleUpdate(
            retired=False, reason="B14 reactivate", confirmation="RETIRE"
        ),
    )
    assert changed is True
    assert updated.is_visible == 1

    result2 = update_package(
        db=db,
        owner=owner,
        package=updated,
        payload=VipPackageUpdate(nama="Rebranded Hidden"),
    )
    assert result2.nama == "Rebranded Hidden"

    result3 = update_package(
        db=db,
        owner=owner,
        package=result2,
        payload=VipPackageUpdate(harga=75000),
    )
    assert result3.harga == 75000

    retired, changed = set_package_retired(
        db, owner, result3,
        VipPackageLifecycleUpdate(
            retired=True, reason="B14 retire", confirmation="RETIRE"
        ),
    )
    assert changed is True
    assert retired.is_visible == 0


def test_existing_entitlement_unaffected_by_hiding_package(b08b_db):
    """B08B: Hiding a package does not revoke, mutate, or touch existing entitlements."""
    db = b08b_db.db
    owner = b08b_db.owner

    package = VipPackage(
        nama="Entitlement Package",
        harga=100000,
        duration_days=30,
        group_id=-1001234567890,
        is_visible=1,
    )
    db.add(package)
    db.commit()
    db.refresh(package)

    expires_at = datetime.now(timezone.utc) + timedelta(days=30)
    entitlement = VipEntitlement(
        user_id=99999,
        package_id=int(package.id),
        source="transaction",
        source_ref="LEGACY-CODE",
        status="active",
        approved_by=owner.id,
        expires_at=expires_at,
    )
    db.add(entitlement)
    db.commit()
    db.refresh(entitlement)

    ent_id = entitlement.id
    ent_status = entitlement.status
    ent_expires = entitlement.expires_at
    ent_source_ref = entitlement.source_ref
    ent_user_id = entitlement.user_id

    from app.schemas.payment_package_write import VipPackageLifecycleUpdate
    from app.services.payment_package_write_service import set_package_retired

    set_package_retired(
        db, owner, package,
        VipPackageLifecycleUpdate(
            retired=True, reason="B14 retire", confirmation="RETIRE"
        ),
    )

    db.expire_all()
    ent_after = db.get(VipEntitlement, ent_id)
    assert ent_after is not None
    assert ent_after.status == ent_status
    assert ent_after.expires_at == ent_expires
    assert ent_after.source_ref == ent_source_ref
    assert ent_after.user_id == ent_user_id


def test_inflight_transaction_survives_package_hiding(b08b_db):
    """B08B: In-flight transaction (T1→T2→T3) survives package hiding.

    T1: visible package → legitimate transaction created
    T2: owner hides package
    T3: transaction data intact, package still resolvable for worker finalization
    """
    db = b08b_db.db
    owner = b08b_db.owner

    package = VipPackage(
        nama="InFlight Package",
        harga=120000,
        duration_days=60,
        group_id=-100999888777,
        is_visible=1,
    )
    db.add(package)
    db.commit()
    db.refresh(package)

    user = PaymentUser(user_id=555555, first_name="InFlight")
    db.add(user)
    db.commit()

    result = create_manual_sale(
        db=db,
        owner=owner,
        payload=ManualSaleRequest(
            request_id="test-inflight-t1",
            user_id=555555,
            package_id=package.id,
            amount=120000,
            owner_password="service-level-placeholder",
        ),
    )
    tx_id = result.transaction.id
    tx_code = result.transaction.transaction_code
    assert result.transaction.status == "pending"

    from app.schemas.payment_package_write import VipPackageLifecycleUpdate
    from app.services.payment_package_write_service import set_package_retired

    set_package_retired(
        db, owner, package,
        VipPackageLifecycleUpdate(
            retired=True, reason="B14 retire", confirmation="RETIRE"
        ),
    )

    db.expire_all()
    tx_after = db.get(PaymentTransaction, tx_id)
    assert tx_after is not None
    assert tx_after.status == "pending"
    assert tx_after.transaction_code == tx_code
    assert tx_after.user_id == 555555
    assert tx_after.harga_bayar == 120000
    assert tx_after.package_label == "InFlight Package"

    items = list(
        db.scalars(
            select(TransactionItem).where(
                TransactionItem.transaction_code == tx_code
            )
        ).all()
    )
    assert len(items) == 1
    assert int(items[0].package_id) == int(package.id)

    pkg_after = db.get(VipPackage, int(items[0].package_id))
    assert pkg_after is not None
    assert pkg_after.is_visible == 0
    assert pkg_after.group_id == -100999888777
    assert pkg_after.duration_days == 60


def test_rejected_hidden_purchase_has_no_side_effects(b08b_db):
    """B08B: Rejected/failed purchase attempt creates zero DB mutations."""
    db = b08b_db.db
    owner = b08b_db.owner

    package = VipPackage(
        nama="SideEffect Package",
        harga=50000,
        duration_days=30,
        group_id=-1001234567890,
        is_visible=0,
    )
    db.add(package)
    db.commit()

    user = PaymentUser(user_id=888888, first_name="NoSideEffect")
    db.add(user)
    db.commit()

    tx_before = db.scalar(select(PaymentTransaction)) is not None
    claim_before = db.scalar(select(ManualClaim)) is not None
    audit_before = db.scalar(select(AuditLog).where(
        AuditLog.action.like("%manual_sale%")
    )) is not None

    with pytest.raises(PaymentManualOperationConflictError):
        create_manual_sale(
            db=db,
            owner=owner,
            payload=ManualSaleRequest(
                request_id="test-no-side-effects",
                user_id=888888,
                package_id=package.id,
                amount=50000,
                owner_password="service-level-placeholder",
            ),
        )

    tx_after = db.scalar(select(PaymentTransaction)) is not None
    claim_after = db.scalar(select(ManualClaim)) is not None
    audit_after = db.scalar(select(AuditLog).where(
        AuditLog.action.like("%manual_sale%")
    )) is not None

    assert tx_before is False
    assert tx_after is False
    assert claim_before is False
    assert claim_after is False
    assert audit_before is False
    assert audit_after is False


def test_package_with_group_id_none_and_empty_link_is_rejected(b08b_db):
    """B08B: Package with group_id=None and empty string link is rejected."""
    db = b08b_db.db
    owner = b08b_db.owner

    package = VipPackage(
        nama="Empty Link None Group",
        harga=50000,
        duration_days=30,
        group_id=None,
        link="",
        is_visible=1,
    )
    db.add(package)
    db.commit()

    user = PaymentUser(user_id=111111, first_name="Test")
    db.add(user)
    db.commit()

    with pytest.raises(PaymentManualOperationConflictError) as exc_info:
        create_manual_sale(
            db=db,
            owner=owner,
            payload=ManualSaleRequest(
                request_id="test-empty-link-none-group",
                user_id=111111,
                package_id=package.id,
                amount=50000,
                owner_password="service-level-placeholder",
            ),
        )

    assert "delivery configuration" in str(exc_info.value)
