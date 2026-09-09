from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AdminUser,
    AuditLog,
    BroadcastMediaType,
    BroadcastTemplate,
)
from app.schemas.broadcast_templates import (
    BroadcastTemplateCreate,
    BroadcastTemplateData,
    BroadcastTemplateUpdate,
)


class BroadcastTemplateNotFoundError(
    Exception
):
    pass


def serialize_broadcast_template(
    row: BroadcastTemplate,
) -> BroadcastTemplateData:
    return BroadcastTemplateData(
        id=row.id,
        name=row.name,
        media_type=row.media_type.value,
        file_id=row.file_id,
        caption=row.caption,
        button_text=row.button_text,
        button_url=row.button_url,
        legacy_created_by=(
            row.legacy_created_by
        ),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def list_broadcast_templates(
    db: Session,
) -> list[BroadcastTemplate]:
    return list(
        db.scalars(
            select(
                BroadcastTemplate
            ).order_by(
                BroadcastTemplate.id
            )
        ).all()
    )


def get_broadcast_template(
    db: Session,
    template_id: int,
) -> BroadcastTemplate:
    row = db.get(
        BroadcastTemplate,
        template_id,
    )

    if row is None:
        raise (
            BroadcastTemplateNotFoundError()
        )

    return row


def create_broadcast_template(
    *,
    db: Session,
    owner: AdminUser,
    payload: BroadcastTemplateCreate,
) -> BroadcastTemplate:
    row = BroadcastTemplate(
        name=payload.name,
        media_type=BroadcastMediaType(
            payload.media_type
        ),
        file_id=payload.file_id,
        caption=payload.caption,
        button_text=(
            payload.button_text
        ),
        button_url=(
            payload.button_url
        ),
        legacy_created_by=None,
    )

    try:
        db.add(row)
        db.flush()

        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action=(
                    "payment.broadcast_template."
                    "create"
                ),
                resource_type=(
                    "broadcast_template"
                ),
                resource_id=str(row.id),
                description=(
                    "Broadcast template dibuat."
                ),
                details={
                    "changed_fields": [
                        "name",
                        "media_type",
                        "file_id",
                        "caption",
                        "button_text",
                        "button_url",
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


def update_broadcast_template(
    *,
    db: Session,
    owner: AdminUser,
    template: BroadcastTemplate,
    payload: BroadcastTemplateUpdate,
) -> tuple[
    BroadcastTemplate,
    list[str],
]:
    values = {
        "name":
            payload.name,
        "media_type":
            BroadcastMediaType(
                payload.media_type
            ),
        "file_id":
            payload.file_id,
        "caption":
            payload.caption,
        "button_text":
            payload.button_text,
        "button_url":
            payload.button_url,
    }

    changed_fields: list[str] = []

    for field_name, new_value in (
        values.items()
    ):
        if (
            getattr(
                template,
                field_name,
            )
            != new_value
        ):
            setattr(
                template,
                field_name,
                new_value,
            )

            changed_fields.append(
                field_name
            )

    if not changed_fields:
        return template, []

    try:
        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action=(
                    "payment.broadcast_template."
                    "update"
                ),
                resource_type=(
                    "broadcast_template"
                ),
                resource_id=str(
                    template.id
                ),
                description=(
                    "Broadcast template "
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
        db.refresh(template)

        return (
            template,
            changed_fields,
        )

    except Exception:
        db.rollback()
        raise
