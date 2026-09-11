from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import PaymentTransaction, Promo, PromoReservation
from app.services.payment_promo_management_service import normalize_promo_code


class PaymentPromoReservationError(Exception):
    pass


class PaymentPromoUnavailableError(PaymentPromoReservationError):
    pass


class PaymentPromoReservationConflictError(PaymentPromoReservationError):
    pass


def _existing_reservation(
    db: Session,
    transaction_code: str,
) -> PromoReservation | None:
    return db.scalar(
        select(PromoReservation)
        .where(
            PromoReservation.transaction_code
            == transaction_code
        )
        .with_for_update()
    )


def _same_existing_reservation(
    reservation: PromoReservation,
    promo_code: str,
) -> bool:
    return (
        normalize_promo_code(reservation.promo_code)
        == promo_code
        and reservation.status in {"reserved", "consumed"}
    )


def reserve_transaction_promo(
    db: Session,
    *,
    transaction: PaymentTransaction,
    promo_code: str,
) -> PromoReservation:
    transaction_code = (transaction.transaction_code or "").strip()
    code = normalize_promo_code(promo_code)
    if not transaction_code or not code:
        raise PaymentPromoReservationError(
            "Transaction code dan promo code wajib tersedia."
        )

    existing = _existing_reservation(
        db,
        transaction_code,
    )
    if existing is not None:
        if _same_existing_reservation(existing, code):
            return existing
        raise PaymentPromoReservationConflictError(
            "Transaction sudah memiliki reservation promo berbeda."
        )

    promo = db.scalar(
        select(Promo)
        .where(Promo.kode == code)
        .with_for_update()
    )
    if promo is None or (
        promo.is_active is not None
        and not bool(promo.is_active)
    ):
        raise PaymentPromoUnavailableError(
            "Promo tidak aktif atau tidak ditemukan."
        )

    # The promo row lock serializes the quota boundary in PostgreSQL.
    # Recheck the reservation after waiting for that lock so concurrent
    # retries of the same transaction become idempotent.
    existing = _existing_reservation(
        db,
        transaction_code,
    )
    if existing is not None:
        if _same_existing_reservation(existing, code):
            return existing
        raise PaymentPromoReservationConflictError(
            "Transaction sudah memiliki reservation promo berbeda."
        )

    used = int(promo.terpakai or 0)
    if (
        promo.kuota is not None
        and used >= int(promo.kuota)
    ):
        raise PaymentPromoUnavailableError(
            "Kuota promo sudah habis."
        )

    promo.terpakai = used + 1
    reservation = PromoReservation(
        transaction_code=transaction_code,
        promo_code=promo.kode,
        user_id=transaction.user_id,
        status="reserved",
        updated_at=datetime.now(timezone.utc),
    )
    db.add(reservation)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise PaymentPromoReservationConflictError(
            "Reservation promo bentrok dengan transaksi lain."
        ) from exc
    return reservation
