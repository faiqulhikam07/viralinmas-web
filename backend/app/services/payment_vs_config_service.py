from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AdminUser,
    AuditLog,
    PaymentVsConfig,
)
from app.schemas.payment_vs_config import (
    PaymentVsConfigData,
    PaymentVsConfigUpdateRequest,
)


class PaymentVsConfigNotFoundError(
    Exception
):
    pass


def serialize_payment_vs_config(
    row: PaymentVsConfig,
) -> PaymentVsConfigData:
    return PaymentVsConfigData(
        legacy_admin_id=(
            row.legacy_admin_id
        ),
        caption=row.caption,
        image_file_id=(
            row.image_file_id
        ),
        prices=row.prices,
        legacy_updated_at=(
            row.legacy_updated_at
        ),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def list_payment_vs_configs(
    db: Session,
) -> list[PaymentVsConfig]:
    return list(
        db.scalars(
            select(
                PaymentVsConfig
            ).order_by(
                PaymentVsConfig
                .legacy_admin_id
            )
        ).all()
    )


def get_payment_vs_config(
    db: Session,
    legacy_admin_id: int,
) -> PaymentVsConfig:
    row = db.get(
        PaymentVsConfig,
        legacy_admin_id,
    )

    if row is None:
        raise (
            PaymentVsConfigNotFoundError()
        )

    return row


def update_payment_vs_config(
    *,
    db: Session,
    owner: AdminUser,
    config: PaymentVsConfig,
    payload: PaymentVsConfigUpdateRequest,
) -> tuple[
    PaymentVsConfig,
    list[str],
]:
    values = {
        "caption":
            payload.caption,
        "image_file_id":
            payload.image_file_id,
        "prices":
            payload.prices,
    }

    changed_fields: list[str] = []

    for field_name, new_value in (
        values.items()
    ):
        if (
            getattr(
                config,
                field_name,
            )
            != new_value
        ):
            setattr(
                config,
                field_name,
                new_value,
            )

            changed_fields.append(
                field_name
            )

    if not changed_fields:
        return config, []

    try:
        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action=(
                    "payment.vs_config.update"
                ),
                resource_type=(
                    "payment_vs_config"
                ),
                resource_id=str(
                    config.legacy_admin_id
                ),
                description=(
                    "Payment VCS config "
                    "diperbarui."
                ),
                details={
                    "changed_fields":
                        changed_fields,
                    "reason":
                        payload.reason,
                    "telegram_api_called":
                        False,
                },
            )
        )

        db.commit()
        db.refresh(config)

        return (
            config,
            changed_fields,
        )

    except Exception:
        db.rollback()
        raise
