"""Canonical verified payment -> order synchronization.

This module deliberately accepts only an already-canonical CommercePayment.
Provider authentication and identity/money validation happen before this
boundary. Browser return/status endpoints never call this service.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CommerceOrder, CommerceOrderStatus, CommercePayment, CommercePaymentStatus


class OrderPaymentSyncConflictError(Exception):
    pass


def synchronize_order_from_verified_payment(
    db: Session,
    *,
    payment: CommercePayment,
) -> tuple[CommerceOrder, bool]:
    """Apply the one canonical payment-derived order transition.

    A payment must already be PAID, which can only happen after verified
    provider evidence. The transition is idempotent and never downgrades or
    resurrects a terminal order.
    """
    if payment.status is not CommercePaymentStatus.PAID:
        raise OrderPaymentSyncConflictError("Payment belum terverifikasi PAID.")

    order = db.scalar(
        select(CommerceOrder)
        .where(CommerceOrder.id == payment.order_id)
        .execution_options(populate_existing=True)
        .with_for_update()
    )
    if order is None:
        raise OrderPaymentSyncConflictError("Order payment tidak ditemukan.")
    if order.status is CommerceOrderStatus.PAID:
        return order, False
    if order.status is not CommerceOrderStatus.AWAITING_PAYMENT:
        raise OrderPaymentSyncConflictError(
            f"Order tidak dapat ditandai PAID dari status {order.status.value}."
        )

    order.status = CommerceOrderStatus.PAID
    db.flush()
    return order, True

