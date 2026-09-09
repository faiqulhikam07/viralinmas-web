from sqlalchemy.orm import Session

from app.models import (
    AdminUser,
    AuditLog,
    PaymentSettings,
)
from app.schemas.payment_settings import (
    PaymentSettingsData,
    PaymentSettingsUpdateRequest,
)


class PaymentSettingsNotFoundError(
    Exception
):
    pass


def serialize_payment_settings(
    row: PaymentSettings,
) -> PaymentSettingsData:
    return PaymentSettingsData(
        id=row.id,
        maintenance_mode=(
            row.maintenance_mode
        ),
        dana_number=row.dana_number,
        qris_file_id=row.qris_file_id,
        banner_file_id=(
            row.banner_file_id
        ),
        main_caption=row.main_caption,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def get_payment_settings(
    db: Session,
) -> PaymentSettings:
    row = db.get(
        PaymentSettings,
        1,
    )

    if row is None:
        raise PaymentSettingsNotFoundError()

    return row


def update_payment_settings(
    *,
    db: Session,
    owner: AdminUser,
    payload: PaymentSettingsUpdateRequest,
) -> tuple[
    PaymentSettings,
    list[str],
]:
    row = get_payment_settings(db)

    values = {
        "maintenance_mode":
            payload.maintenance_mode,
        "dana_number":
            payload.dana_number,
        "qris_file_id":
            payload.qris_file_id,
        "banner_file_id":
            payload.banner_file_id,
        "main_caption":
            payload.main_caption,
    }

    changed_fields: list[str] = []

    for field_name, new_value in (
        values.items()
    ):
        if (
            getattr(
                row,
                field_name,
            )
            != new_value
        ):
            setattr(
                row,
                field_name,
                new_value,
            )

            changed_fields.append(
                field_name
            )

    if not changed_fields:
        return row, []

    try:
        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action=(
                    "payment.settings.update"
                ),
                resource_type=(
                    "payment_settings"
                ),
                resource_id="1",
                description=(
                    "Payment operational "
                    "settings diperbarui."
                ),
                details={
                    "changed_fields":
                        changed_fields,
                    "reason":
                        payload.reason,
                },
            )
        )

        db.commit()
        db.refresh(row)

        return (
            row,
            changed_fields,
        )

    except Exception:
        db.rollback()
        raise
