from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    AdminUser,
    AuditLog,
    Promo,
)
from app.schemas.payment_promos import (
    PaymentPromoCreate,
    PaymentPromoData,
    PaymentPromoUpdate,
)


class PaymentPromoNotFoundError(Exception):
    pass


class PaymentPromoConflictError(Exception):
    pass


def normalize_promo_code(code: str) -> str:
    return code.strip().upper()


def serialize_payment_promo(
    promo: Promo,
) -> PaymentPromoData:
    return PaymentPromoData(
        kode=promo.kode,
        kuota=promo.kuota,
        terpakai=int(promo.terpakai or 0),
        harga=promo.harga,
        persen=promo.persen,
        type=promo.type,
        is_active=(
            True
            if promo.is_active is None
            else bool(promo.is_active)
        ),
    )


def list_payment_promos(
    db: Session,
) -> list[Promo]:
    return list(
        db.scalars(
            select(Promo).order_by(Promo.kode)
        ).all()
    )


def get_payment_promo(
    db: Session,
    code: str,
) -> Promo:
    promo = db.get(
        Promo,
        normalize_promo_code(code),
    )
    if promo is None:
        raise PaymentPromoNotFoundError()
    return promo


def create_payment_promo(
    *,
    db: Session,
    owner: AdminUser,
    payload: PaymentPromoCreate,
) -> Promo:
    promo = Promo(
        kode=payload.kode,
        kuota=payload.kuota,
        terpakai=0,
        harga=payload.harga,
        persen=payload.persen,
        type=payload.type,
        is_active=True,
    )

    try:
        db.add(promo)
        db.flush()
        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action="payment.promo.create",
                resource_type="promo",
                resource_id=promo.kode,
                description=(
                    f"Promo dibuat: {promo.kode}"
                ),
                details={
                    "type": promo.type,
                    "kuota": promo.kuota,
                    "harga": promo.harga,
                    "persen": promo.persen,
                },
            )
        )
        db.commit()
        db.refresh(promo)
        return promo
    except IntegrityError as exc:
        db.rollback()
        raise PaymentPromoConflictError() from exc
    except Exception:
        db.rollback()
        raise


def update_payment_promo(
    *,
    db: Session,
    owner: AdminUser,
    promo: Promo,
    payload: PaymentPromoUpdate,
) -> tuple[Promo, list[str]]:
    changed_fields: list[str] = []
    values = {
        "kuota": payload.kuota,
        "harga": payload.harga,
        "persen": payload.persen,
        "type": payload.type,
    }

    for field_name, value in values.items():
        if getattr(promo, field_name) != value:
            setattr(promo, field_name, value)
            changed_fields.append(field_name)

    if not changed_fields:
        return promo, []

    try:
        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action="payment.promo.update",
                resource_type="promo",
                resource_id=promo.kode,
                description=(
                    f"Promo diperbarui: {promo.kode}"
                ),
                details={
                    "changed_fields": changed_fields,
                    "values": {
                        field_name: getattr(promo, field_name)
                        for field_name in changed_fields
                    },
                },
            )
        )
        db.commit()
        db.refresh(promo)
        return promo, changed_fields
    except Exception:
        db.rollback()
        raise


def set_payment_promo_active(
    *,
    db: Session,
    owner: AdminUser,
    promo: Promo,
    is_active: bool,
) -> tuple[Promo, bool]:
    current = (
        True
        if promo.is_active is None
        else bool(promo.is_active)
    )
    desired = bool(is_active)
    if current == desired:
        return promo, False

    promo.is_active = desired
    action = (
        "payment.promo.activate"
        if desired
        else "payment.promo.deactivate"
    )
    try:
        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action=action,
                resource_type="promo",
                resource_id=promo.kode,
                description=(
                    f"Promo {'diaktifkan' if desired else 'dinonaktifkan'}: "
                    f"{promo.kode}"
                ),
                details={
                    "is_active": desired,
                },
            )
        )
        db.commit()
        db.refresh(promo)
        return promo, True
    except Exception:
        db.rollback()
        raise
