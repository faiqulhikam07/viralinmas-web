import pytest
from sqlalchemy.exc import IntegrityError

from app.models import PaymentTransaction, Promo, PromoReservation
from app.services.payment_promo_finalization_service import (
    release_transaction_promo,
)
from app.services.payment_promo_reservation_service import (
    PaymentPromoReservationConflictError,
    PaymentPromoUnavailableError,
    reserve_transaction_promo,
)


class ReservationDb:
    def __init__(self, values, *, flush_error=None):
        self.values = list(values)
        self.flush_error = flush_error
        self.added = []
        self.flushes = 0
        self.rollbacks = 0

    def scalar(self, _query):
        return self.values.pop(0) if self.values else None

    def add(self, row):
        self.added.append(row)

    def flush(self):
        self.flushes += 1
        if self.flush_error is not None:
            raise self.flush_error

    def rollback(self):
        self.rollbacks += 1


def transaction(code="TRX-1", user_id=123):
    return PaymentTransaction(
        transaction_code=code,
        user_id=user_id,
    )


def promo(*, active=True, used=0, quota=2):
    return Promo(
        kode="HEMAT",
        kuota=quota,
        terpakai=used,
        harga=5000,
        persen=None,
        type="fixed",
        is_active=active,
    )


def test_disabled_promo_cannot_be_reserved():
    db = ReservationDb([None, promo(active=False)])

    with pytest.raises(PaymentPromoUnavailableError):
        reserve_transaction_promo(
            db,
            transaction=transaction(),
            promo_code=" hemat ",
        )

    assert db.added == []
    assert db.flushes == 0


def test_reservation_increments_quota_and_is_transaction_scoped():
    db = ReservationDb([None, promo()])
    row = reserve_transaction_promo(
        db,
        transaction=transaction(),
        promo_code=" hemat ",
    )

    assert isinstance(row, PromoReservation)
    assert row.transaction_code == "TRX-1"
    assert row.promo_code == "HEMAT"
    assert row.user_id == 123
    assert row.status == "reserved"
    assert db.added == [row]
    assert db.flushes == 1


def test_unlimited_quota_can_be_reserved():
    unlimited = promo(used=25, quota=None)
    db = ReservationDb([None, unlimited])

    row = reserve_transaction_promo(
        db,
        transaction=transaction(),
        promo_code="HEMAT",
    )

    assert row.status == "reserved"
    assert unlimited.terpakai == 26
    assert db.added == [row]
    assert db.flushes == 1


def test_reservation_is_idempotent_for_reserved_or_consumed_row():
    existing = PromoReservation(
        transaction_code="TRX-1",
        promo_code="HEMAT",
        status="reserved",
    )
    db = ReservationDb([existing])

    assert reserve_transaction_promo(
        db,
        transaction=transaction(),
        promo_code="HEMAT",
    ) is existing
    assert db.added == []

    existing.status = "consumed"
    db = ReservationDb([existing])
    assert reserve_transaction_promo(
        db,
        transaction=transaction(),
        promo_code="HEMAT",
    ) is existing


def test_reservation_rejects_exhausted_quota_and_released_conflict():
    db = ReservationDb([None, promo(used=2, quota=2)])
    with pytest.raises(PaymentPromoUnavailableError):
        reserve_transaction_promo(
            db,
            transaction=transaction(),
            promo_code="HEMAT",
        )

    released = PromoReservation(
        transaction_code="TRX-1",
        promo_code="HEMAT",
        status="released",
    )
    db = ReservationDb([released])
    with pytest.raises(PaymentPromoReservationConflictError):
        reserve_transaction_promo(
            db,
            transaction=transaction(),
            promo_code="HEMAT",
        )


def test_reservation_integrity_conflict_rolls_back():
    db = ReservationDb(
        [None, promo(), None],
        flush_error=IntegrityError(
            "duplicate",
            {},
            Exception("duplicate"),
        ),
    )
    with pytest.raises(PaymentPromoReservationConflictError):
        reserve_transaction_promo(
            db,
            transaction=transaction(),
            promo_code="HEMAT",
        )
    assert db.rollbacks == 1


def test_existing_reserved_transaction_can_release_after_disable():
    existing = PromoReservation(
        transaction_code="TRX-1",
        promo_code="HEMAT",
        status="reserved",
    )
    disabled = promo(active=False, used=1)
    db = ReservationDb([existing, disabled])
    tx = transaction()
    tx.promo_used = "HEMAT"

    assert release_transaction_promo(
        db,
        transaction=tx,
    ) is True
    assert existing.status == "released"
    assert disabled.terpakai == 0
