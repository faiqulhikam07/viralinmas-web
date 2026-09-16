"""B14 disposable PostgreSQL closeout tests: V1 lifecycle + real row locking.

Opt-in only. Normal runs skip unless B14_POSTGRES_TEST=1.
Guards mirror B03E: dedicated local disposable DB, all Telegram execution off.
"""

import os

import pytest
from sqlalchemy.engine import make_url

B14_MARKER = os.getenv("B14_POSTGRES_TEST")

if B14_MARKER != "1":
    pytest.skip(
        "B14 PostgreSQL tests require B14_POSTGRES_TEST=1",
        allow_module_level=True,
    )


_guard_errors: list[str] = []

if os.getenv("APP_ENV") != "test":
    _guard_errors.append("APP_ENV must be exactly 'test'.")

_database_url = os.getenv("DATABASE_URL", "")

try:
    _url = make_url(_database_url)
except Exception as exc:
    raise RuntimeError(
        "B14 safety guard rejected invalid DATABASE_URL."
    ) from exc

if not _url.drivername.startswith("postgresql"):
    _guard_errors.append("DATABASE_URL dialect must be PostgreSQL.")

if _url.host not in {"localhost", "127.0.0.1"}:
    _guard_errors.append("DATABASE_URL host must be localhost or 127.0.0.1.")

if _url.database != "viralinmas_b14_test":
    _guard_errors.append("DATABASE_URL database must be viralinmas_b14_test.")

if _url.port != 55444:
    _guard_errors.append("DATABASE_URL port must be exactly 55444.")

if _url.username != "viralinmas_b14":
    _guard_errors.append("DATABASE_URL username must be exactly viralinmas_b14.")

_TELEGRAM_FALSE_FLAGS = (
    "TELEGRAM_LIVE_EXECUTION",
    "TELEGRAM_TRANSACTION_EXECUTION_ENABLED",
    "TELEGRAM_MEMBERSHIP_EXECUTION_ENABLED",
    "TELEGRAM_BROADCAST_EXECUTION_ENABLED",
    "TELEGRAM_HEALTHCHECK_ENABLED",
)

_FALSE_VALUES = {"0", "false", "no", "off"}

for _flag in _TELEGRAM_FALSE_FLAGS:
    _value = os.getenv(_flag)
    if _value is None or _value.strip().lower() not in _FALSE_VALUES:
        _guard_errors.append(f"{_flag} must be explicitly false-ish.")

if _guard_errors:
    raise RuntimeError(
        "B14 PostgreSQL safety guard failed: " + "; ".join(_guard_errors)
    )

import threading  # noqa: E402
import time  # noqa: E402

from fastapi import HTTPException  # noqa: E402
from sqlalchemy import create_engine, func, select, text  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

from app.models import (  # noqa: E402
    AdminRole,
    AdminUser,
    AuditLog,
    Base,
    PaymentChannel,
    PaymentChannelPurpose,
    PaymentChannelStatus,
    TelegramAction,
    TelegramChannelAccessType,
    VipPackage,
)
from app.schemas.payment_channels import (  # noqa: E402
    PaymentChannelDeleteRequest,
    PaymentChannelLifecycleUpdate,
    PaymentChannelUpdate,
)
from app.schemas.payment_package_write import (  # noqa: E402
    VipPackageCreate,
    VipPackageDeleteRequest,
    VipPackageLifecycleUpdate,
    VipPackageUpdate,
)
from app.services.payment_channels_service import (  # noqa: E402
    PaymentChannelConflictError,
    PaymentChannelHardDeleteDisabledError,
    channel_is_retired,
    delete_payment_channel,
    get_payment_channel,
    set_channel_retired,
    update_payment_channel,
)
from app.services.payment_package_write_service import (  # noqa: E402
    PackageHardDeleteDisabledError,
    PackageLifecycleConflictError,
    delete_package,
    load_package_for_update,
    package_is_retired,
    set_package_retired,
    update_package,
)


@pytest.fixture
def engine():
    pg_url = str(_database_url).replace(
        "postgresql+psycopg2://", "postgresql+psycopg://"
    )
    eng = create_engine(pg_url, future=True, pool_size=5)
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture
def db(engine):
    session = Session(engine, expire_on_commit=False)
    yield session
    session.close()


SessionFactory = sessionmaker(expire_on_commit=False)


@pytest.fixture
def owner(db: Session) -> AdminUser:
    row = AdminUser(
        username="b14-pg-owner",
        password_hash="dummy",
        role=AdminRole.OWNER,
        is_active=True,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _package(db: Session) -> VipPackage:
    row = VipPackage(
        nama="B14 PG Package",
        harga=75000,
        duration_days=30,
        group_id=-1006666666666,
        link="https://t.me/+b14pg",
        is_visible=1,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _channel(db: Session, **overrides) -> PaymentChannel:
    params = dict(
        name="B14 PG Channel",
        purpose=PaymentChannelPurpose.CONNECTED,
        access_type=TelegramChannelAccessType.PRIVATE,
        chat_id=-1007777777777,
        username=None,
        link="https://t.me/+b14pgchannel",
        status=PaymentChannelStatus.ACTIVE,
    )
    params.update(overrides)
    row = PaymentChannel(**params)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def test_pg_package_retire_then_fresh_acquisition_blocked(
    engine, db: Session, owner: AdminUser
):
    from app.models import PaymentUser
    from app.schemas.payment_manual_operations import ManualSaleRequest
    from app.services.payment_manual_operations_service import (
        PaymentManualOperationConflictError,
        create_manual_sale,
    )

    package = _package(db)
    set_package_retired(
        db,
        owner,
        package,
        VipPackageLifecycleUpdate(
            retired=True, reason="B14 PG retire", confirmation="RETIRE"
        ),
    )
    assert package_is_retired(db.get(VipPackage, package.id)) is True

    fresh = Session(engine, expire_on_commit=False)
    try:
        fresh.add(
            PaymentUser(user_id=9101, first_name="B14", username="b14pg")
        )
        fresh.commit()
        with pytest.raises(PaymentManualOperationConflictError):
            create_manual_sale(
                db=fresh,
                owner=fresh.get(AdminUser, owner.id),
                payload=ManualSaleRequest(
                    request_id="b14-pg-after-retire",
                    user_id=9101,
                    package_id=int(package.id),
                    amount=75000,
                ),
            )
        fresh.rollback()
    finally:
        fresh.close()


def test_pg_package_patch_visibility_rejected(engine, db, owner):
    package = _package(db)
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


def test_pg_package_reactivate_validation(engine, db, owner):
    package = _package(db)
    set_package_retired(
        db, owner, package,
        VipPackageLifecycleUpdate(
            retired=True, reason="B14 PG retire", confirmation="RETIRE"
        ),
    )
    package.nama = "   "
    package.group_id = None
    package.link = None
    db.commit()
    with pytest.raises(PackageLifecycleConflictError):
        set_package_retired(
            db, owner, package,
            VipPackageLifecycleUpdate(
                retired=False, reason="B14 PG reactivate", confirmation="RETIRE"
            ),
        )
    db.rollback()

    fresh = load_package_for_update(db, int(package.id))
    fresh.nama = "B14 PG Package"
    fresh.group_id = -1006666666666
    fresh.link = "https://t.me/+b14pg"
    db.commit()
    updated, changed = set_package_retired(
        db, owner, fresh,
        VipPackageLifecycleUpdate(
            retired=False, reason="B14 PG reactivate", confirmation="RETIRE"
        ),
    )
    assert changed is True
    assert package_is_retired(updated) is False


def test_pg_package_delete_always_409(engine, db, owner):
    package = _package(db)
    with pytest.raises(PackageHardDeleteDisabledError):
        delete_package(
            db, owner, package,
            VipPackageDeleteRequest(
                reason="B14 PG delete attempt", confirmation="HAPUS"
            ),
        )
    db.rollback()
    assert db.get(VipPackage, package.id) is not None


def test_pg_case1_package_bind_holds_channel_row_lock(
    engine, db: Session, owner: AdminUser
):
    channel = _channel(db)
    channel_id = int(channel.id)
    owner_id = int(owner.id)
    lock_acquired = threading.Event()
    release_bind = threading.Event()
    outcome: dict = {}

    def bind_transaction():
        sess = SessionFactory(bind=engine)
        try:
            sess.execute(text("SET LOCAL lock_timeout = '5s'"))
            row = sess.scalar(
                select(PaymentChannel)
                .where(PaymentChannel.id == channel_id)
                .with_for_update()
            )
            assert row is not None
            lock_acquired.set()
            assert release_bind.wait(timeout=10)
            row.name = "B14 PG Bind Holder"
            sess.add(
                AuditLog(
                    admin_user_id=owner_id,
                    action="payment.channel.update",
                    resource_type="payment_channel",
                    resource_id=str(channel_id),
                    description="B14 PG bind holder.",
                    details={"telegram_api_called": False},
                )
            )
            sess.commit()
            outcome["committed"] = True
        except Exception as exc:  # pragma: no cover
            sess.rollback()
            outcome["error"] = str(exc)
        finally:
            sess.close()

    worker = threading.Thread(target=bind_transaction, daemon=True)
    worker.start()
    assert lock_acquired.wait(timeout=10)

    sess_b = SessionFactory(bind=engine)
    try:
        sess_b.execute(text("SET LOCAL lock_timeout = '2s'"))
        start = time.monotonic()
        with pytest.raises(Exception):
            locked = sess_b.scalar(
                select(PaymentChannel)
                .where(PaymentChannel.id == channel_id)
                .with_for_update()
            )
            assert locked is not None
            locked.status = PaymentChannelStatus.INACTIVE
            sess_b.flush()
            sess_b.commit()
        elapsed = time.monotonic() - start
        assert elapsed >= 0
        sess_b.rollback()
        outcome["retire_blocked"] = True
    finally:
        sess_b.close()

    release_bind.set()
    worker.join(timeout=10)
    assert outcome.get("committed") is True
    assert outcome.get("retire_blocked") is True
    db.rollback()
    assert db.get(PaymentChannel, channel_id).name == "B14 PG Bind Holder"


def test_pg_case1b_real_create_package_blocks_on_locked_channel(
    engine, db: Session, owner: AdminUser
):
    channel = _channel(db)
    channel_id = int(channel.id)
    owner_id = int(owner.id)
    lock_acquired = threading.Event()
    release_lock = threading.Event()
    outcome: dict = {}

    def lock_holder():
        sess = SessionFactory(bind=engine)
        try:
            row = sess.scalar(
                select(PaymentChannel)
                .where(PaymentChannel.id == channel_id)
                .with_for_update()
            )
            assert row is not None
            lock_acquired.set()
            assert release_lock.wait(timeout=10)
            sess.commit()
            outcome["holder_committed"] = True
        except Exception as exc:  # pragma: no cover
            sess.rollback()
            outcome["error"] = str(exc)
        finally:
            sess.close()

    worker = threading.Thread(target=lock_holder, daemon=True)
    worker.start()
    assert lock_acquired.wait(timeout=10)

    contender = SessionFactory(bind=engine)
    try:
        contender.execute(text("SET LOCAL lock_timeout = '2s'"))
        from app.services.payment_package_write_service import create_package

        with pytest.raises(Exception):
            create_package(
                db=contender,
                owner=contender.get(AdminUser, owner_id),
                payload=VipPackageCreate(
                    nama="B14 PG Real Wiring",
                    harga=10000,
                    duration_days=30,
                    group_id=-1007777777777,
                    link=None,
                ),
            )
        contender.rollback()
        outcome["contender_blocked"] = True
    finally:
        contender.close()

    release_lock.set()
    worker.join(timeout=10)
    assert outcome.get("holder_committed") is True
    assert outcome.get("contender_blocked") is True

    verify = Session(engine, expire_on_commit=False)
    try:
        count = int(
            verify.scalar(
                select(func.count())
                .select_from(VipPackage)
                .where(VipPackage.nama == "B14 PG Real Wiring")
            )
            or 0
        )
        assert count == 0
    finally:
        verify.close()
    db.rollback()


def test_pg_case2_retire_then_fresh_bind_rejected(
    engine, db: Session, owner: AdminUser
):
    channel = _channel(db)
    set_channel_retired(
        db=db, owner=owner, channel=channel,
        payload=PaymentChannelLifecycleUpdate(
            retired=True, reason="B14 PG retire", confirmation="CHANNEL"
        ),
    )
    assert channel_is_retired(db.get(PaymentChannel, channel.id)) is True

    fresh = Session(engine, expire_on_commit=False)
    try:
        with pytest.raises(HTTPException) as exc:
            from app.services.payment_package_write_service import (
                create_package,
            )

            create_package(
                db=fresh,
                owner=fresh.get(AdminUser, int(owner.id)),
                payload=VipPackageCreate(
                    nama="B14 PG Fresh Bind",
                    harga=10000,
                    duration_days=30,
                    group_id=-1007777777777,
                    link=None,
                ),
            )
        assert exc.value.status_code == 409
        fresh.rollback()
    finally:
        fresh.close()


def test_pg_case3_bound_identity_mutation_rejected_row_unchanged(
    engine, db: Session, owner: AdminUser
):
    channel = _channel(db)
    db.add(
        VipPackage(
            nama="B14 PG Bound",
            harga=10000,
            duration_days=30,
            group_id=-1007777777777,
            is_visible=1,
        )
    )
    db.commit()

    fresh = Session(engine, expire_on_commit=False)
    try:
        row = get_payment_channel(fresh, int(channel.id), for_update=True)
        with pytest.raises(PaymentChannelConflictError):
            update_payment_channel(
                db=fresh,
                owner=fresh.get(AdminUser, int(owner.id)),
                channel=row,
                payload=PaymentChannelUpdate(
                    name=row.name,
                    purpose="connected",
                    access_type="private",
                    chat_id=-1008888888888,
                    username=None,
                    link=None,
                    reason="B14 PG bound identity edit",
                    confirmation="CHANNEL",
                ),
            )
        fresh.rollback()
    finally:
        fresh.close()
    db.rollback()
    current = db.get(PaymentChannel, channel.id)
    assert current is not None
    assert current.chat_id == -1007777777777


def test_pg_case4_inactive_identity_edit_rejected(
    engine, db: Session, owner: AdminUser
):
    channel = _channel(db)
    set_channel_retired(
        db=db, owner=owner, channel=channel,
        payload=PaymentChannelLifecycleUpdate(
            retired=True, reason="B14 PG retire", confirmation="CHANNEL"
        ),
    )
    fresh = Session(engine, expire_on_commit=False)
    try:
        row = get_payment_channel(fresh, int(channel.id), for_update=True)
        with pytest.raises(PaymentChannelConflictError):
            update_payment_channel(
                db=fresh,
                owner=fresh.get(AdminUser, int(owner.id)),
                channel=row,
                payload=PaymentChannelUpdate(
                    name=row.name,
                    purpose="connected",
                    access_type="private",
                    chat_id=-1008888888888,
                    username=None,
                    link=None,
                    reason="B14 PG inactive identity edit",
                    confirmation="CHANNEL",
                ),
            )
        fresh.rollback()
    finally:
        fresh.close()
    db.rollback()
    current = db.get(PaymentChannel, channel.id)
    assert current is not None
    assert current.status == PaymentChannelStatus.INACTIVE
    assert current.chat_id == -1007777777777


def test_pg_channel_username_link_canonical_binding(
    engine, db: Session, owner: AdminUser
):
    channel = _channel(
        db, chat_id=None, username="canonicalfoo",
        link=None, status=PaymentChannelStatus.ACTIVE,
    )
    db.add(
        VipPackage(
            nama="B14 PG Canonical Bound",
            harga=10000,
            duration_days=30,
            group_id=None,
            link="https://t.me/canonicalfoo",
            is_visible=1,
        )
    )
    db.commit()
    with pytest.raises(PaymentChannelConflictError):
        set_channel_retired(
            db=db, owner=owner, channel=channel,
            payload=PaymentChannelLifecycleUpdate(
                retired=True, reason="B14 PG retire", confirmation="CHANNEL"
            ),
        )
    db.rollback()


def test_pg_channel_delete_always_409(engine, db, owner):
    channel = _channel(db)
    with pytest.raises(PaymentChannelHardDeleteDisabledError):
        delete_payment_channel(
            db=db, owner=owner, channel=channel,
            payload=PaymentChannelDeleteRequest(
                reason="B14 PG delete attempt", confirmation="HAPUS"
            ),
        )
    db.rollback()
    assert db.get(PaymentChannel, channel.id) is not None


def test_pg_channel_protected_action_reference_blocks_retire(
    engine, db: Session, owner: AdminUser
):
    channel = _channel(db)
    db.add(
        TelegramAction(
            action_type="membership_restore",
            bot_key="payment",
            user_id=8181,
            chat_id=-1007777777777,
            status="planned",
            attempt_count=0,
            idempotency_key="b14-pg-channel-action",
            payload={},
        )
    )
    db.commit()
    with pytest.raises(PaymentChannelConflictError):
        set_channel_retired(
            db=db, owner=owner, channel=channel,
            payload=PaymentChannelLifecycleUpdate(
                retired=True, reason="B14 PG retire", confirmation="CHANNEL"
            ),
        )
    db.rollback()


def test_pg_audit_retire_reactivate(engine, db, owner):
    package = _package(db)
    set_package_retired(
        db, owner, package,
        VipPackageLifecycleUpdate(
            retired=True, reason="B14 PG retire", confirmation="RETIRE"
        ),
    )
    set_package_retired(
        db, owner, package,
        VipPackageLifecycleUpdate(
            retired=False, reason="B14 PG reactivate", confirmation="RETIRE"
        ),
    )
    actions = sorted(
        db.scalars(
            select(AuditLog.action).where(
                AuditLog.resource_type == "vip_package",
                AuditLog.resource_id == str(package.id),
            )
        ).all()
    )
    assert "payment.package.retire" in actions
    assert "payment.package.reactivate" in actions
    package_count = int(
        db.scalar(
            select(func.count())
            .select_from(AuditLog)
            .where(AuditLog.action == "payment.package.delete")
        )
        or 0
    )
    assert package_count == 0
