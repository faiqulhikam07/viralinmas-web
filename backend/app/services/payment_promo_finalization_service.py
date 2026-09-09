from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import PaymentTransaction, Promo, PromoReservation


class PaymentPromoFinalizationError(Exception):
    pass


def consume_transaction_promo(
    db: Session,
    *,
    transaction: PaymentTransaction,
) -> bool:
    code = (transaction.transaction_code or "").strip()
    if not code or not (transaction.promo_used or "").strip():
        return False

    reservation = db.scalar(
        select(PromoReservation)
        .where(PromoReservation.transaction_code == code)
        .with_for_update()
    )
    if reservation is None:
        # Legacy transaction: payment-bot approval also does not increment again.
        return False
    if reservation.status != "reserved":
        return False

    reservation.status = "consumed"
    reservation.updated_at = datetime.now(timezone.utc)
    db.flush()
    return True


def release_transaction_promo(
    db: Session,
    *,
    transaction: PaymentTransaction,
) -> bool:
    code = (transaction.transaction_code or "").strip()
    promo_code = (transaction.promo_used or "").strip().upper()
    if not promo_code:
        return False

    reservation = None
    if code:
        reservation = db.scalar(
            select(PromoReservation)
            .where(PromoReservation.transaction_code == code)
            .with_for_update()
        )

    if reservation is not None:
        if reservation.status != "reserved":
            return False
        reservation.status = "released"
        reservation.updated_at = datetime.now(timezone.utc)
        promo_code = (reservation.promo_code or promo_code).strip().upper()
    # If reservation is missing, preserve payment-bot legacy fallback and
    # decrement promo usage once by transaction.promo_used.

    promo = db.scalar(
        select(Promo)
        .where(Promo.kode == promo_code)
        .with_for_update()
    )
    if promo is not None:
        promo.terpakai = max(0, int(promo.terpakai or 0) - 1)

    db.flush()
    return True
