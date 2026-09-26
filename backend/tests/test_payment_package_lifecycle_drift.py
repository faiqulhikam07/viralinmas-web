"""
B08C — Pending Transaction / Package Lifecycle Drift Safety

Closes the B08B lifecycle gap: group_id, link, and duration_days are read
LIVE at transaction finalization (no snapshot exists for them). While a
non-terminal transaction (pending/processing) references a package, these
fields must not be mutated, otherwise the old transaction could silently
finalize against a different Telegram target, static link, or entitlement
duration.

Canonical lifecycle:
- statuses: pending / processing (non-terminal)
- statuses: approved / rejected (terminal)

Blocks:
- group_id mutation while pending/processing transaction exists (delivery target)
- link mutation while pending/processing transaction exists (static delivery)
- duration_days mutation while pending/processing transaction exists (expiry)

Allows:
- same-value updates
- is_visible mutation (new-purchase gate only)
- harga mutation (price snapshotted in TransactionItem.package_price_snapshot)
- nama mutation (snapshot fallback, presentation-only)
- fulfillment-critical mutation after transaction reaches terminal state
  (subject to B08A active-entitlement rules for group_id)
"""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import Integer, JSON, MetaData, create_engine, func, select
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
from app.schemas.payment_package_write import (
    VipPackageCreate,
    VipPackageUpdate,
)
from app.services.payment_package_write_service import (
    create_package,
    update_package,
)


MODELS = (
    AdminUser,
    AuditLog,
    PaymentChannel,
    PaymentTransaction,
    TransactionItem,
    VipEntitlement,
    VipPackage,
)


@pytest.fixture
def b08c_db():
    """Isolated in-memory database for B08C tests."""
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
            id=11,
            username="b08c-owner",
            password_hash="fake",
            role=AdminRole.OWNER,
            is_active=True,
        )
        db.add(owner)
        db.commit()
        yield SimpleNamespace(db=db, owner=owner)
        db.rollback()
        engine.dispose()


def _telegram_package(
    *,
    group_id: int | None = -100111222333,
    link: str | None = None,
    duration_days: int | None = 30,
    nama: str = "B08C Telegram Package",
) -> VipPackageCreate:
    return VipPackageCreate(
        nama=nama,
        harga=50000,
        duration_days=duration_days,
        group_id=group_id,
        link=link,
        is_visible=1,
    )


def _static_package(
    *,
    link: str = "https://t.me/+b08cStaticLink",
    duration_days: int | None = 30,
    nama: str = "B08C Static Package",
) -> VipPackageCreate:
    return VipPackageCreate(
        nama=nama,
        harga=50000,
        duration_days=duration_days,
        group_id=None,
        link=link,
        is_visible=1,
    )


def _make_pending_transaction(
    db: Session,
    *,
    package: VipPackage,
    status: str = "pending",
    transaction_code: str = "B08C-TX-1",
    user_id: int = 90001,
) -> TransactionItem:
    db.add(
        PaymentTransaction(
            user_id=user_id,
            package_type="single",
            package_label=package.nama,
            harga_bayar=package.harga,
            status=status,
            transaction_code=transaction_code,
            source="self_service",
        )
    )
    db.flush()
    item = TransactionItem(
        transaction_code=transaction_code,
        package_id=int(package.id),
        package_name_snapshot=str(package.nama),
        package_price_snapshot=package.harga,
    )
    db.add(item)
    db.flush()
    return item


def _count_audit_logs(db: Session) -> int:
    return int(
        db.scalar(select(func.count()).select_from(AuditLog)) or 0
    )


def test_pending_transaction_blocks_group_id_change(b08c_db):
    """B08C-A: group_id mutation blocked while pending transaction exists."""
    db = b08c_db.db
    owner = b08c_db.owner
    package = create_package(db, owner, _telegram_package())
    _make_pending_transaction(db, package=package)

    with pytest.raises(HTTPException) as exc_info:
        update_package(
            db=db,
            owner=owner,
            package=package,
            payload=VipPackageUpdate(group_id=-100222333444),
        )

    assert exc_info.value.status_code == 409
    assert "sedang berlangsung" in exc_info.value.detail
    assert package.group_id == -100111222333


def test_pending_transaction_blocks_static_link_change(b08c_db):
    """B08C-B: static link mutation blocked while pending transaction exists."""
    db = b08c_db.db
    owner = b08c_db.owner
    package = create_package(db, owner, _static_package())
    _make_pending_transaction(db, package=package)

    with pytest.raises(HTTPException) as exc_info:
        update_package(
            db=db,
            owner=owner,
            package=package,
            payload=VipPackageUpdate(link="https://t.me/+changedLink"),
        )

    assert exc_info.value.status_code == 409
    assert "sedang berlangsung" in exc_info.value.detail
    assert package.link == "https://t.me/+b08cStaticLink"


def test_pending_transaction_blocks_static_to_telegram_switch(b08c_db):
    """B08C-C: static→Telegram target switch blocked while pending."""
    db = b08c_db.db
    owner = b08c_db.owner
    package = create_package(db, owner, _static_package())
    _make_pending_transaction(db, package=package)

    with pytest.raises(HTTPException) as exc_info:
        update_package(
            db=db,
            owner=owner,
            package=package,
            payload=VipPackageUpdate(group_id=-100999888777, link=None),
        )

    assert exc_info.value.status_code == 409
    assert package.group_id is None
    assert package.link == "https://t.me/+b08cStaticLink"


def test_pending_transaction_blocks_telegram_to_static_switch(b08c_db):
    """B08C-D: Telegram→static target switch blocked while pending."""
    db = b08c_db.db
    owner = b08c_db.owner
    package = create_package(db, owner, _telegram_package())
    _make_pending_transaction(db, package=package)

    with pytest.raises(HTTPException) as exc_info:
        update_package(
            db=db,
            owner=owner,
            package=package,
            payload=VipPackageUpdate(group_id=None, link="https://t.me/+switched"),
        )

    assert exc_info.value.status_code == 409
    assert package.group_id == -100111222333
    assert package.link is None


def test_pending_transaction_blocks_duration_days_change(b08c_db):
    """B08C-E: duration_days mutation blocked while pending transaction exists."""
    db = b08c_db.db
    owner = b08c_db.owner
    package = create_package(db, owner, _telegram_package(duration_days=30))
    _make_pending_transaction(db, package=package)

    with pytest.raises(HTTPException) as exc_info:
        update_package(
            db=db,
            owner=owner,
            package=package,
            payload=VipPackageUpdate(duration_days=90),
        )

    assert exc_info.value.status_code == 409
    assert "sedang berlangsung" in exc_info.value.detail
    assert package.duration_days == 30


def test_processing_transaction_also_blocks_mutation(b08c_db):
    """B08C: processing (claimed) transaction also counts as non-terminal."""
    db = b08c_db.db
    owner = b08c_db.owner
    package = create_package(db, owner, _telegram_package())
    _make_pending_transaction(db, package=package, status="processing")

    with pytest.raises(HTTPException) as exc_info:
        update_package(
            db=db,
            owner=owner,
            package=package,
            payload=VipPackageUpdate(group_id=-100333444555),
        )

    assert exc_info.value.status_code == 409


def test_same_value_update_remains_allowed_with_pending_transaction(b08c_db):
    """B08C-F: same-value updates are not blocked."""
    db = b08c_db.db
    owner = b08c_db.owner
    package = create_package(
        db,
        owner,
        _telegram_package(
            group_id=-100111222333,
            link="https://t.me/+sameValue",
            duration_days=30,
        ),
    )
    _make_pending_transaction(db, package=package)

    result = update_package(
        db=db,
        owner=owner,
        package=package,
        payload=VipPackageUpdate(group_id=-100111222333),
    )
    assert result.group_id == -100111222333

    result = update_package(
        db=db,
        owner=owner,
        package=result,
        payload=VipPackageUpdate(link="https://t.me/+sameValue"),
    )
    assert result.link == "https://t.me/+sameValue"

    result = update_package(
        db=db,
        owner=owner,
        package=result,
        payload=VipPackageUpdate(duration_days=30),
    )
    assert result.duration_days == 30


def test_blank_to_blank_link_is_same_value(b08c_db):
    """B08C-F: link "" -> "   " treated as same-value (normalized)."""
    db = b08c_db.db
    owner = b08c_db.owner
    package = create_package(
        db,
        owner,
        _telegram_package(group_id=-100111222333, link=None),
    )
    _make_pending_transaction(db, package=package)

    result = update_package(
        db=db,
        owner=owner,
        package=package,
        payload=VipPackageUpdate(link="   "),
    )
    assert (result.link or "").strip() == ""


def test_is_visible_change_rejected_use_lifecycle(b08c_db):
    """B14-V1: generic PATCH visibility bypass is rejected; use lifecycle."""
    db = b08c_db.db
    owner = b08c_db.owner
    package = create_package(db, owner, _telegram_package())
    _make_pending_transaction(db, package=package)

    with pytest.raises(HTTPException) as exc:
        update_package(
            db=db,
            owner=owner,
            package=package,
            payload=VipPackageUpdate(is_visible=0),
        )
    assert exc.value.status_code == 409
    db.rollback()
    assert int(db.get(VipPackage, package.id).is_visible or 0) == 1


def test_price_change_allowed_with_pending_transaction(b08c_db):
    """B08C-H: harga is snapshotted; price change remains allowed."""
    db = b08c_db.db
    owner = b08c_db.owner
    package = create_package(db, owner, _telegram_package())
    item = _make_pending_transaction(db, package=package)
    assert item.package_price_snapshot == 50000

    result = update_package(
        db=db,
        owner=owner,
        package=package,
        payload=VipPackageUpdate(harga=75000),
    )
    assert result.harga == 75000


def test_name_change_allowed_with_pending_transaction(b08c_db):
    """B08C-NAME: nama has snapshot fallback; presentation-only."""
    db = b08c_db.db
    owner = b08c_db.owner
    package = create_package(db, owner, _telegram_package())
    item = _make_pending_transaction(db, package=package)
    assert item.package_name_snapshot == "B08C Telegram Package"

    result = update_package(
        db=db,
        owner=owner,
        package=package,
        payload=VipPackageUpdate(nama="Renamed Package"),
    )
    assert result.nama == "Renamed Package"


def _seed_active_entitlement(
    db: Session,
    *,
    package: VipPackage,
    user_id: int = 91001,
    expires_at: datetime | None = None,
) -> VipEntitlement:
    entitlement = VipEntitlement(
        user_id=user_id,
        package_id=int(package.id),
        status="active",
        expires_at=expires_at,
    )
    db.add(entitlement)
    db.commit()
    return entitlement


def test_active_entitlement_does_not_block_static_link_change(b08c_db):
    """B08A parity: link mutation is guarded only by in-flight transactions."""
    db = b08c_db.db
    owner = b08c_db.owner
    package = create_package(db, owner, _static_package())
    _seed_active_entitlement(db, package=package)

    result = update_package(
        db=db,
        owner=owner,
        package=package,
        payload=VipPackageUpdate(link="https://t.me/+activeEntitlementLink"),
    )

    assert result.link == "https://t.me/+activeEntitlementLink"
    assert result.group_id is None


def test_active_entitlement_does_not_block_duration_days_change(b08c_db):
    """B08A parity: duration_days is guarded only by in-flight transactions."""
    db = b08c_db.db
    owner = b08c_db.owner
    package = create_package(
        db,
        owner,
        _telegram_package(duration_days=30),
    )
    _seed_active_entitlement(db, package=package)

    result = update_package(
        db=db,
        owner=owner,
        package=package,
        payload=VipPackageUpdate(duration_days=90),
    )

    assert result.duration_days == 90


def test_active_entitlement_still_blocks_group_id_change(b08c_db):
    """B08A parity: group_id remains guarded by active entitlements."""
    db = b08c_db.db
    owner = b08c_db.owner
    package = create_package(db, owner, _telegram_package())
    _seed_active_entitlement(db, package=package)

    with pytest.raises(HTTPException) as exc_info:
        update_package(
            db=db,
            owner=owner,
            package=package,
            payload=VipPackageUpdate(group_id=-100999888777),
        )

    assert exc_info.value.status_code == 409
    assert package.group_id == -100111222333


@pytest.mark.parametrize(
    "terminal_status",
    ["approved", "rejected"],
)
def test_terminal_transaction_unblocks_previously_blocked_mutation(
    b08c_db, terminal_status
):
    """B08C-I: after terminal state, blocked mutations become allowed."""
    db = b08c_db.db
    owner = b08c_db.owner
    package = create_package(
        db,
        owner,
        _telegram_package(
            group_id=-100111222333,
            link=None,
            duration_days=30,
        ),
    )
    _make_pending_transaction(db, package=package, status=terminal_status)

    result = update_package(
        db=db,
        owner=owner,
        package=package,
        payload=VipPackageUpdate(group_id=-100999888777),
    )
    assert result.group_id == -100999888777

    result = update_package(
        db=db,
        owner=owner,
        package=result,
        payload=VipPackageUpdate(link="https://t.me/+afterTerminal"),
    )
    assert result.link == "https://t.me/+afterTerminal"

    result = update_package(
        db=db,
        owner=owner,
        package=result,
        payload=VipPackageUpdate(duration_days=120),
    )
    assert result.duration_days == 120


def test_b08a_active_entitlement_guard_still_works(b08c_db):
    """B08C-J: B08A active-entitlement group_id guard is preserved."""
    db = b08c_db.db
    owner = b08c_db.owner
    package = create_package(db, owner, _telegram_package())
    db.add(
        VipEntitlement(
            user_id=91001,
            package_id=int(package.id),
            source="transaction",
            source_ref="B08A-TX",
            status="active",
            approved_by=owner.id,
            expires_at=datetime.now(timezone.utc) + timedelta(days=30),
        )
    )
    db.commit()

    with pytest.raises(HTTPException) as exc_info:
        update_package(
            db=db,
            owner=owner,
            package=package,
            payload=VipPackageUpdate(group_id=-100555666777),
        )

    assert exc_info.value.status_code == 409
    assert "member aktif" in exc_info.value.detail
    assert package.group_id == -100111222333


def test_blocked_mutations_leave_package_unchanged(b08c_db):
    """B08C-K: rejected mutations mutate nothing."""
    db = b08c_db.db
    owner = b08c_db.owner
    package = create_package(
        db,
        owner,
        _telegram_package(
            group_id=-100111222333,
            link="https://t.me/+stable",
            duration_days=30,
        ),
    )
    _make_pending_transaction(db, package=package)

    for payload in (
        VipPackageUpdate(group_id=-100222333444),
        VipPackageUpdate(link="https://t.me/+drift"),
        VipPackageUpdate(duration_days=365),
    ):
        with pytest.raises(HTTPException) as exc_info:
            update_package(
                db=db,
                owner=owner,
                package=package,
                payload=payload,
            )
        assert exc_info.value.status_code == 409
        assert package.group_id == -100111222333
        assert package.link == "https://t.me/+stable"
        assert package.duration_days == 30


def test_no_rejected_audit_persistence(b08c_db):
    """B08C-L: rejected mutations write no audit log."""
    db = b08c_db.db
    owner = b08c_db.owner
    package = create_package(db, owner, _telegram_package())
    _make_pending_transaction(db, package=package)

    before = _count_audit_logs(db)

    for payload in (
        VipPackageUpdate(group_id=-100222333444),
        VipPackageUpdate(duration_days=60),
    ):
        with pytest.raises(HTTPException):
            update_package(
                db=db,
                owner=owner,
                package=package,
                payload=payload,
            )

    after = _count_audit_logs(db)
    assert after == before


def test_delivery_configuration_still_accepted_b08b_path(b08c_db):
    """B08C-M: B08B delivery validation context still passes (no drift)."""
    db = b08c_db.db
    owner = b08c_db.owner

    telegram_pkg = create_package(
        db,
        owner,
        _telegram_package(),
    )
    assert telegram_pkg.group_id == -100111222333
    assert telegram_pkg.link is None

    static_null_group = create_package(
        db,
        owner,
        _static_package(link="https://t.me/+validStatic", nama="Static Null"),
    )
    assert static_null_group.group_id is None
    assert static_null_group.link == "https://t.me/+validStatic"

    static_zero_group = create_package(
        db,
        owner,
        VipPackageCreate(
            nama="Static Zero Group",
            harga=50000,
            duration_days=30,
            group_id=0,
            link="https://t.me/+zeroGroupStatic",
            is_visible=1,
        ),
    )
    assert static_zero_group.group_id == 0
    assert static_zero_group.link == "https://t.me/+zeroGroupStatic"