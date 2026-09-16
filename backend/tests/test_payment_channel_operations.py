from datetime import (
    datetime,
    timezone,
)

import pytest
from pydantic import ValidationError
from sqlalchemy import JSON, MetaData, create_engine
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
    PaymentChannelCreate,
    PaymentChannelUpdate,
)
from app.services.payment_channels_service import (
    create_payment_channel,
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


def make_owner(db: Session) -> AdminUser:
    row = AdminUser(
        id=1,
        username="owner-test",
        password_hash="test",
        role=AdminRole.OWNER,
        is_active=True,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def make_channel(db: Session) -> PaymentChannel:
    row = PaymentChannel(
        name="Legacy Channel",
        purpose=(
            PaymentChannelPurpose.CONNECTED
        ),
        access_type=(
            TelegramChannelAccessType.PRIVATE
        ),
        chat_id=-1001234567890,
        username=None,
        link="https://t.me/+legacy-test",
        status=(
            PaymentChannelStatus.ACTIVE
        ),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def test_channel_confirmation_required():
    with pytest.raises(
        ValidationError
    ):
        PaymentChannelCreate(
            name="Test",
            purpose="connected",
            access_type="private",
            chat_id=-1001,
            username=None,
            link=None,
            reason="test",
            confirmation="WRONG",
        )


def test_channel_identifier_required():
    with pytest.raises(
        ValidationError
    ):
        PaymentChannelCreate(
            name="Test",
            purpose="connected",
            access_type="private",
            chat_id=None,
            username=None,
            link=None,
            reason="test",
            confirmation="CHANNEL",
        )


def test_create_channel_audit_avoids_private_identifiers(db: Session):
    owner = make_owner(db)

    payload = PaymentChannelCreate(
        name="Test Channel",
        purpose="connected",
        access_type="private",
        chat_id=-1009999999999,
        username="private_test_user",
        link=(
            "https://t.me/"
            "+private-test-link"
        ),
        reason="create registry",
        confirmation="CHANNEL",
    )

    row = create_payment_channel(
        db=db,
        owner=owner,
        payload=payload,
    )

    assert row.id is not None
    assert (
        row.status
        == PaymentChannelStatus.UNKNOWN
    )

    audits = db.query(AuditLog).filter(
        AuditLog.action == "payment.channel.update"
    ).all()
    created = db.query(AuditLog).filter(
        AuditLog.action == "payment.channel.create"
    ).all()
    assert len(created) == 1

    audit_text = str(
        created[0].details
    )

    assert (
        "private_test_user"
        not in audit_text
    )

    assert (
        "private-test-link"
        not in audit_text
    )

    assert (
        "-1009999999999"
        not in audit_text
    )

    assert (
        created[0].details[
            "telegram_api_called"
        ]
        is False
    )


def test_identifier_change_resets_verification(db: Session):
    owner = make_owner(db)
    row = make_channel(db)

    payload = PaymentChannelUpdate(
        name=row.name,
        purpose="connected",
        access_type="private",
        chat_id=row.chat_id,
        username=None,
        link=(
            "https://t.me/"
            "+new-private-link"
        ),
        reason="update invite",
        confirmation="CHANNEL",
    )

    updated, changed = (
        update_payment_channel(
            db=db,
            owner=owner,
            channel=row,
            payload=payload,
        )
    )

    assert "link" in changed

    assert (
        updated.status
        == PaymentChannelStatus.UNKNOWN
    )

    assert (
        updated.last_checked_at
        is None
    )

    audit = db.query(AuditLog).filter(
        AuditLog.action == "payment.channel.update"
    ).order_by(AuditLog.id.desc()).first()

    assert audit is not None
    assert (
        audit.details[
            "verification_reset"
        ]
        is True
    )

    assert (
        "new-private-link"
        not in str(
            audit.details
        )
    )


def test_name_change_preserves_verification(db: Session):
    owner = make_owner(db)
    row = make_channel(db)
    previous_check = (
        row.last_checked_at
    )

    payload = PaymentChannelUpdate(
        name="Renamed Channel",
        purpose="connected",
        access_type="private",
        chat_id=row.chat_id,
        username=None,
        link=row.link,
        reason="rename registry",
        confirmation="CHANNEL",
    )

    updated, changed = (
        update_payment_channel(
            db=db,
            owner=owner,
            channel=row,
            payload=payload,
        )
    )

    assert changed == ["name"]

    assert (
        updated.status
        == PaymentChannelStatus.ACTIVE
    )


def test_legacy_at_username_does_not_reset_verification(db: Session):
    owner = make_owner(db)
    row = make_channel(db)

    row.username = (
        "@legacy_channel_user"
    )
    db.commit()
    db.refresh(row)

    payload = PaymentChannelUpdate(
        name="Renamed Legacy Channel",
        purpose="connected",
        access_type="private",
        chat_id=row.chat_id,
        username=(
            "@legacy_channel_user"
        ),
        link=row.link,
        reason="rename legacy registry",
        confirmation="CHANNEL",
    )

    updated, changed = (
        update_payment_channel(
            db=db,
            owner=owner,
            channel=row,
            payload=payload,
        )
    )

    assert changed == ["name"]

    assert (
        updated.username
        == "@legacy_channel_user"
    )

    assert (
        updated.status
        == PaymentChannelStatus.ACTIVE
    )
