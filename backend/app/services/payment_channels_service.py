from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AdminUser,
    AuditLog,
    PaymentChannel,
    PaymentChannelPurpose,
    PaymentChannelStatus,
    TelegramChannelAccessType,
)
from app.schemas.payment_channels import (
    PaymentChannelCreate,
    PaymentChannelData,
    PaymentChannelUpdate,
)


class PaymentChannelNotFoundError(
    Exception
):
    pass


def serialize_payment_channel(
    row: PaymentChannel,
) -> PaymentChannelData:
    return PaymentChannelData(
        id=row.id,
        name=row.name,
        purpose=row.purpose.value,
        access_type=row.access_type.value,
        chat_id=row.chat_id,
        username=row.username,
        link=row.link,
        status=row.status.value,
        last_checked_at=row.last_checked_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def list_payment_channels(
    db: Session,
) -> list[PaymentChannel]:
    return list(
        db.scalars(
            select(
                PaymentChannel
            ).order_by(
                PaymentChannel.id
            )
        ).all()
    )


def get_payment_channel(
    db: Session,
    channel_id: int,
) -> PaymentChannel:
    row = db.get(
        PaymentChannel,
        channel_id,
    )

    if row is None:
        raise PaymentChannelNotFoundError()

    return row


def create_payment_channel(
    *,
    db: Session,
    owner: AdminUser,
    payload: PaymentChannelCreate,
) -> PaymentChannel:
    row = PaymentChannel(
        name=payload.name,
        purpose=PaymentChannelPurpose(
            payload.purpose
        ),
        access_type=(
            TelegramChannelAccessType(
                payload.access_type
            )
        ),
        chat_id=payload.chat_id,
        username=payload.username,
        link=payload.link,
        status=(
            PaymentChannelStatus.UNKNOWN
        ),
        last_checked_at=None,
    )

    try:
        db.add(row)
        db.flush()

        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action=(
                    "payment.channel.create"
                ),
                resource_type=(
                    "payment_channel"
                ),
                resource_id=str(row.id),
                description=(
                    "Payment channel "
                    "registry dibuat."
                ),
                details={
                    "changed_fields": [
                        "name",
                        "purpose",
                        "access_type",
                        "chat_id",
                        "username",
                        "link",
                    ],
                    "reason":
                        payload.reason,
                    "telegram_api_called":
                        False,
                },
            )
        )

        db.commit()
        db.refresh(row)

        return row

    except Exception:
        db.rollback()
        raise


def normalize_username_for_compare(
    value: str | None,
) -> str | None:
    if value is None:
        return None

    clean = value.strip()

    if clean.startswith("@"):
        clean = clean[1:]

    return clean or None


def update_payment_channel(
    *,
    db: Session,
    owner: AdminUser,
    channel: PaymentChannel,
    payload: PaymentChannelUpdate,
) -> tuple[
    PaymentChannel,
    list[str],
]:
    values = {
        "name":
            payload.name,
        "purpose":
            PaymentChannelPurpose(
                payload.purpose
            ),
        "access_type":
            TelegramChannelAccessType(
                payload.access_type
            ),
        "chat_id":
            payload.chat_id,
        "username":
            payload.username,
        "link":
            payload.link,
    }

    changed_fields: list[str] = []

    for field_name, new_value in (
        values.items()
    ):
        current_value = getattr(
            channel,
            field_name,
        )

        if field_name == "username":
            values_equal = (
                normalize_username_for_compare(
                    current_value
                )
                == normalize_username_for_compare(
                    new_value
                )
            )
        else:
            values_equal = (
                current_value
                == new_value
            )

        if not values_equal:
            setattr(
                channel,
                field_name,
                new_value,
            )

            changed_fields.append(
                field_name
            )

    if not changed_fields:
        return channel, []

    identifier_fields = {
        "access_type",
        "chat_id",
        "username",
        "link",
    }

    verification_reset = bool(
        identifier_fields.intersection(
            changed_fields
        )
    )

    if verification_reset:
        channel.status = (
            PaymentChannelStatus.UNKNOWN
        )

        channel.last_checked_at = None

    try:
        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action=(
                    "payment.channel.update"
                ),
                resource_type=(
                    "payment_channel"
                ),
                resource_id=str(
                    channel.id
                ),
                description=(
                    "Payment channel "
                    "registry diperbarui."
                ),
                details={
                    "changed_fields":
                        changed_fields,
                    "reason":
                        payload.reason,
                    "verification_reset":
                        verification_reset,
                    "telegram_api_called":
                        False,
                },
            )
        )

        db.commit()
        db.refresh(channel)

        return (
            channel,
            changed_fields,
        )

    except Exception:
        db.rollback()
        raise
