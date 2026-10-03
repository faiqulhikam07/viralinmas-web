from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import AdminUser, AuditLog, PaymentBotAdmin
from app.schemas.payment_talent import (
    PaymentTalentCreatePayload,
    PaymentTalentData,
    PaymentTalentUpdatePayload,
)


class PaymentTalentNotFoundError(Exception):
    pass


class PaymentTalentConflictError(Exception):
    pass


def serialize_payment_talent(row: PaymentBotAdmin) -> PaymentTalentData:
    return PaymentTalentData(
        id=row.id,
        nama=row.nama,
        vs_enabled=row.vs_enabled,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def list_payment_talents(db: Session) -> list[PaymentBotAdmin]:
    return list(
        db.scalars(
            select(PaymentBotAdmin).order_by(PaymentBotAdmin.id)
        ).all()
    )


def get_payment_talent(db: Session, talent_id: int) -> PaymentBotAdmin:
    row = db.get(PaymentBotAdmin, talent_id)
    if row is None:
        raise PaymentTalentNotFoundError()
    return row


def create_payment_talent(
    *,
    db: Session,
    owner: AdminUser,
    payload: PaymentTalentCreatePayload,
) -> PaymentBotAdmin:
    row = PaymentBotAdmin(
        id=payload.id,
        nama=payload.nama,
        vs_enabled=payload.vs_enabled,
    )
    try:
        db.add(row)
        db.flush()
        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action="payment.talent.create",
                resource_type="payment_bot_admin",
                resource_id=str(payload.id),
                description="Talent Payment Bot dibuat.",
                details={"vs_enabled": payload.vs_enabled},
            )
        )
        db.commit()
        db.refresh(row)
        return row
    except IntegrityError as exc:
        db.rollback()
        raise PaymentTalentConflictError() from exc
    except Exception:
        db.rollback()
        raise


def update_payment_talent(
    *,
    db: Session,
    owner: AdminUser,
    talent: PaymentBotAdmin,
    payload: PaymentTalentUpdatePayload,
) -> tuple[PaymentBotAdmin, list[str]]:
    changed_fields: list[str] = []
    for field_name, new_value in {
        "nama": payload.nama,
        "vs_enabled": payload.vs_enabled,
    }.items():
        if getattr(talent, field_name) != new_value:
            setattr(talent, field_name, new_value)
            changed_fields.append(field_name)

    if not changed_fields:
        return talent, []

    db.add(
        AuditLog(
            admin_user_id=owner.id,
            action="payment.talent.update",
            resource_type="payment_bot_admin",
            resource_id=str(talent.id),
            description="Talent Payment Bot diperbarui.",
            details={"changed_fields": changed_fields},
        )
    )
    db.commit()
    db.refresh(talent)
    return talent, changed_fields


def delete_payment_talent(
    *,
    db: Session,
    owner: AdminUser,
    talent: PaymentBotAdmin,
) -> None:
    talent_id = talent.id
    db.delete(talent)
    db.add(
        AuditLog(
            admin_user_id=owner.id,
            action="payment.talent.delete",
            resource_type="payment_bot_admin",
            resource_id=str(talent_id),
            description="Talent Payment Bot dihapus.",
        )
    )
    db.commit()
