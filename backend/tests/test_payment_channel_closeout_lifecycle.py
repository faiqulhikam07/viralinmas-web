"""B14 — channel retire/reactivate + identity guard tests under V1 policy."""

import pytest
from sqlalchemy import JSON, MetaData, create_engine, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.models import (
    AdminRole,
    AdminUser,
    AuditLog,
    PaymentChannel,
    PaymentChannelPurpose,
    PaymentChannelStatus,
    TelegramAction,
    TelegramChannelAccessType,
    VipEntitlement,
    VipPackage,
)
from app.schemas.payment_channels import (
    PaymentChannelDeleteRequest,
    PaymentChannelLifecycleUpdate,
    PaymentChannelUpdate,
)
from app.services.payment_channels_service import (
    HARD_DELETE_DISABLED_MESSAGE,
    PaymentChannelConflictError,
    PaymentChannelHardDeleteDisabledError,
    canonical_channel_identity,
    channel_is_retired,
    delete_payment_channel,
    find_matching_channel_for_update,
    identities_match,
    set_channel_retired,
    update_payment_channel,
)


MODELS = (
    AdminUser,
    AuditLog,
    PaymentChannel,
    TelegramAction,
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
def channel(db: Session) -> PaymentChannel:
    row = PaymentChannel(
        name="B14 Channel",
        purpose=PaymentChannelPurpose.CONNECTED,
        access_type=TelegramChannelAccessType.PRIVATE,
        chat_id=-1002222222222,
        username=None,
        link="https://t.me/+b14channel",
        status=PaymentChannelStatus.ACTIVE,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def lifecycle_payload(retired: bool) -> PaymentChannelLifecycleUpdate:
    return PaymentChannelLifecycleUpdate(
        retired=retired,
        reason="B14 channel lifecycle test",
        confirmation="CHANNEL",
    )


def delete_payload() -> PaymentChannelDeleteRequest:
    return PaymentChannelDeleteRequest(
        reason="B14 channel delete test",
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


def test_retire_and_reactivate_success(
    db: Session, owner: AdminUser, channel: PaymentChannel
):
    updated, changed = set_channel_retired(db=db, owner=owner, channel=channel, payload=lifecycle_payload(True)
    )
    assert changed is True
    assert channel_is_retired(updated) is True
    assert updated.status == PaymentChannelStatus.INACTIVE
    assert audit_count(db, "payment.channel.retire") == 1

    updated, changed = set_channel_retired(db=db, owner=owner, channel=channel, payload=lifecycle_payload(False)
    )
    assert changed is True
    assert channel_is_retired(updated) is False
    assert updated.status == PaymentChannelStatus.UNKNOWN
    assert audit_count(db, "payment.channel.reactivate") == 1


def test_repeated_retire_idempotent(
    db: Session, owner: AdminUser, channel: PaymentChannel
):
    set_channel_retired(db=db, owner=owner, channel=channel, payload=lifecycle_payload(True))
    _, changed = set_channel_retired(db=db, owner=owner, channel=channel, payload=lifecycle_payload(True)
    )
    assert changed is False
    assert audit_count(db, "payment.channel.retire") == 1


def test_delete_always_409_even_when_unused(
    db: Session, owner: AdminUser, channel: PaymentChannel
):
    channel_id = int(channel.id)
    with pytest.raises(PaymentChannelHardDeleteDisabledError) as exc:
        delete_payment_channel(db=db, owner=owner, channel=channel, payload=delete_payload())
    assert HARD_DELETE_DISABLED_MESSAGE in str(exc.value)
    db.rollback()
    assert db.get(PaymentChannel, channel_id) is not None
    assert audit_count(db, "payment.channel.delete") == 0


def test_bound_channel_cannot_retire(
    db: Session, owner: AdminUser, channel: PaymentChannel
):
    db.add(
        VipPackage(
            nama="Bound Package",
            harga=50000,
            duration_days=30,
            group_id=-1002222222222,
            is_visible=1,
        )
    )
    db.commit()

    with pytest.raises(PaymentChannelConflictError) as exc:
        set_channel_retired(db=db, owner=owner, channel=channel, payload=lifecycle_payload(True))
    assert "paket vip" in str(exc.value).lower()
    db.rollback()
    assert db.get(PaymentChannel, channel.id) is not None
    assert audit_count(db, "payment.channel.retire") == 0


def test_canonical_username_link_matching_blocks_retire(
    db: Session, owner: AdminUser
):
    row = PaymentChannel(
        name="Username Channel",
        purpose=PaymentChannelPurpose.CONNECTED,
        access_type=TelegramChannelAccessType.PUBLIC,
        chat_id=None,
        username="foo",
        link=None,
        status=PaymentChannelStatus.ACTIVE,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    db.add(
        VipPackage(
            nama="Linked Package",
            harga=10000,
            duration_days=30,
            group_id=None,
            link="https://t.me/foo",
            is_visible=1,
        )
    )
    db.commit()

    with pytest.raises(PaymentChannelConflictError):
        set_channel_retired(db=db, owner=owner, channel=row, payload=lifecycle_payload(True))


def test_numeric_chat_binding_detected(
    db: Session, owner: AdminUser, channel: PaymentChannel
):
    db.add(
        VipPackage(
            nama="Numeric Bound",
            harga=10000,
            duration_days=30,
            group_id=-1002222222222,
            is_visible=1,
        )
    )
    db.commit()
    with pytest.raises(PaymentChannelConflictError):
        set_channel_retired(db=db, owner=owner, channel=channel, payload=lifecycle_payload(True))


def test_canonical_identity_equivalence_matrix():
    assert identities_match(
        canonical_channel_identity(
            chat_id=None, username="foo", link=None
        ),
        canonical_channel_identity(
            chat_id=None, username="@FOO", link=None
        ),
    )
    assert identities_match(
        canonical_channel_identity(
            chat_id=None, username="foo", link=None
        ),
        canonical_channel_identity(
            chat_id=None, username=None, link="https://t.me/foo"
        ),
    )
    assert identities_match(
        canonical_channel_identity(
            chat_id=None, username=None, link="http://t.me/foo"
        ),
        canonical_channel_identity(
            chat_id=None, username="@foo", link=None
        ),
    )
    assert not identities_match(
        canonical_channel_identity(
            chat_id=None, username="foo", link=None
        ),
        canonical_channel_identity(
            chat_id=None, username="foobar", link=None
        ),
    )


def test_inactive_channel_cannot_be_newly_bound(
    db: Session, owner: AdminUser, channel: PaymentChannel
):
    from fastapi import HTTPException

    from app.schemas.payment_package_write import VipPackageCreate
    from app.services.payment_package_write_service import create_package

    set_channel_retired(db=db, owner=owner, channel=channel, payload=lifecycle_payload(True))
    with pytest.raises(HTTPException) as exc:
        create_package(
            db=db,
            owner=owner,
            payload=VipPackageCreate(
                nama="New Bind",
                harga=10000,
                duration_days=30,
                group_id=-1002222222222,
                link=None,
            ),
        )
    assert exc.value.status_code == 409
    db.rollback()


def test_inactive_identity_edit_rejected_row_unchanged(
    db: Session, owner: AdminUser, channel: PaymentChannel
):
    set_channel_retired(db=db, owner=owner, channel=channel, payload=lifecycle_payload(True))
    with pytest.raises(PaymentChannelConflictError):
        update_payment_channel(
            db=db,
            owner=owner,
            channel=channel,
            payload=PaymentChannelUpdate(
                name=channel.name,
                purpose="connected",
                access_type="private",
                chat_id=-1003333333333,
                username=None,
                link=None,
                reason="edit while inactive",
                confirmation="CHANNEL",
            ),
        )
    db.rollback()
    fresh = db.get(PaymentChannel, channel.id)
    assert fresh is not None
    assert fresh.status == PaymentChannelStatus.INACTIVE
    assert fresh.chat_id == -1002222222222


def test_identity_change_blocked_with_bound_package(
    db: Session, owner: AdminUser, channel: PaymentChannel
):
    db.add(
        VipPackage(
            nama="Bound Package",
            harga=50000,
            duration_days=30,
            group_id=-1002222222222,
            is_visible=1,
        )
    )
    db.commit()

    with pytest.raises(PaymentChannelConflictError):
        update_payment_channel(
            db=db,
            owner=owner,
            channel=channel,
            payload=PaymentChannelUpdate(
                name=channel.name,
                purpose="connected",
                access_type="private",
                chat_id=-1003333333333,
                username=None,
                link=None,
                reason="unsafe identity change",
                confirmation="CHANNEL",
            ),
        )


def test_scoped_guard_allows_unrelated_entitlement(
    db: Session, owner: AdminUser, channel: PaymentChannel
):
    db.add(
        VipEntitlement(
            user_id=123,
            package_id=9999,
            status="active",
            expires_at=None,
        )
    )
    db.commit()

    updated, changed = update_payment_channel(
        db=db,
        owner=owner,
        channel=channel,
        payload=PaymentChannelUpdate(
            name=channel.name,
            purpose="connected",
            access_type="private",
            chat_id=-1003333333333,
            username=None,
            link=None,
            reason="scoped identity change",
            confirmation="CHANNEL",
        ),
    )
    assert "chat_id" in changed
    assert updated.chat_id == -1003333333333


def test_name_only_change_allowed_with_bound_package(
    db: Session, owner: AdminUser, channel: PaymentChannel
):
    db.add(
        VipPackage(
            nama="Bound Package",
            harga=50000,
            duration_days=30,
            group_id=-1002222222222,
            is_visible=1,
        )
    )
    db.commit()

    updated, changed = update_payment_channel(
        db=db,
        owner=owner,
        channel=channel,
        payload=PaymentChannelUpdate(
            name="Renamed B14 Channel",
            purpose="connected",
            access_type="private",
            chat_id=-1002222222222,
            username=None,
            link="https://t.me/+b14channel",
            reason="safe rename",
            confirmation="CHANNEL",
        ),
    )
    assert changed == ["name"]
    assert updated.name == "Renamed B14 Channel"
    assert updated.status == PaymentChannelStatus.ACTIVE


def test_failed_identity_update_does_not_mutate(
    db: Session, owner: AdminUser, channel: PaymentChannel
):
    db.add(
        VipPackage(
            nama="Bound Package",
            harga=50000,
            duration_days=30,
            group_id=-1002222222222,
            is_visible=1,
        )
    )
    db.commit()
    original_chat_id = channel.chat_id

    with pytest.raises(PaymentChannelConflictError):
        update_payment_channel(
            db=db,
            owner=owner,
            channel=channel,
            payload=PaymentChannelUpdate(
                name="Attempted Rename",
                purpose="connected",
                access_type="private",
                chat_id=-1003333333333,
                username=None,
                link=None,
                reason="unsafe identity change",
                confirmation="CHANNEL",
            ),
        )

    db.rollback()
    fresh = db.get(PaymentChannel, channel.id)
    assert fresh is not None
    assert fresh.chat_id == original_chat_id
    assert fresh.name == "B14 Channel"


def test_fail_closed_without_capability_attrs(owner: AdminUser, channel: PaymentChannel):
    class LegacyFakeDb:
        def __init__(self, row):
            self.row = row

    with pytest.raises(Exception):
        find_matching_channel_for_update(
            LegacyFakeDb(channel),  # type: ignore[arg-type]
            target_chat_id=-1002222222222,
            target_link=None,
        )
