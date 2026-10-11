"""Opt-in concurrency proof on a disposable loopback PostgreSQL test DB."""
import os
import threading
from urllib.parse import urlsplit
from uuid import uuid4

import pytest

if os.getenv("COMMERCE_MANUAL_POSTGRES_TEST") != "1":
    pytest.skip("Manual Commerce PostgreSQL race test is opt-in.", allow_module_level=True)
if os.getenv("APP_ENV") != "test":
    raise RuntimeError("APP_ENV harus test.")

url = os.getenv("DATABASE_URL", "")
parts = urlsplit(url.replace("postgresql+psycopg", "http", 1))
name = parts.path.lstrip("/").lower()
if not url.startswith("postgresql+psycopg://") or parts.hostname not in {"localhost", "127.0.0.1", "::1"}:
    raise RuntimeError("Hanya PostgreSQL loopback yang boleh digunakan.")
if not name.endswith("_test") or any(word in name for word in ("prod", "live", "staging")):
    raise RuntimeError("Database harus disposable dan bernama *_test.")

from sqlalchemy import create_engine, func, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.models import (  # noqa: E402
    AdminRole, AdminUser, CommerceManualMethodSettings, CommerceOrder, CommerceOrderStatus, CommercePayment,
    CommercePaymentStatus, Customer, Product, ProductOffer, ProductPlan,
    RentalEntitlement,
)
from app.services.commerce_manual_payment_service import (  # noqa: E402
    create_manual_checkout, decide, submit_proof,
)


def test_concurrent_owner_approval_materializes_one_entitlement(monkeypatch):
    suffix = uuid4().hex[:12]
    product_slug = f"manual-race-{suffix}"
    offer_slug = f"offer-{suffix}"
    monkeypatch.setattr(settings, "commerce_manual_allowed_offers", f"{product_slug}:{offer_slug}")
    monkeypatch.setattr(settings, "commerce_manual_dana_instructions", "Instruksi synthetic test")
    engine = create_engine(url, pool_size=4, max_overflow=2)
    try:
        with Session(engine) as db:
            flags = db.get(CommerceManualMethodSettings, 1)
            assert flags is not None
            flags.dana_enabled = True
            db.commit()
            customer = Customer(telegram_user_id=int(uuid4().hex[:14], 16), is_active=True)
            owner = AdminUser(username=f"manual-race-{suffix}", password_hash="synthetic",
                              role=AdminRole.OWNER, is_active=True)
            product = Product(slug=product_slug, name="Synthetic race", is_active=True)
            db.add_all([customer, owner, product])
            db.flush()
            plan = ProductPlan(product_id=product.id, code="RACE", slug="race",
                               name="Race", is_active=True)
            db.add(plan)
            db.flush()
            db.add(ProductOffer(plan_id=plan.id, slug=offer_slug, name="Rental",
                                offer_type="rental", duration_days=30, price=10000, is_active=True))
            db.commit()
            customer_id, owner_id = customer.id, owner.id
            checkout = create_manual_checkout(
                db, customer=customer, product_slug=product_slug, offer_slug=offer_slug,
                request_id=f"manual-race-{suffix}", method="DANA",
            )
            reference, order_id = checkout.payment.payment_reference, checkout.order.id
            submit_proof(db, customer_id=customer_id, reference=reference,
                         content=b"%PDF-1.4\nsynthetic test\n%%EOF", mime="application/pdf")

        barrier = threading.Barrier(2)
        outcomes: list[str] = []
        errors: list[Exception] = []

        def approve():
            try:
                with Session(engine) as db:
                    owner = db.get(AdminUser, owner_id)
                    barrier.wait(timeout=15)
                    outcomes.append(decide(db, reference=reference, owner=owner,
                                           approve=True, reason="Bukti cocok").review_status)
            except Exception as exc:
                errors.append(exc)

        workers = [threading.Thread(target=approve) for _ in range(2)]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(timeout=30)
        assert not any(worker.is_alive() for worker in workers)
        assert errors == []
        assert outcomes == ["APPROVED", "APPROVED"]
        with Session(engine) as db:
            assert db.scalar(select(CommerceOrder.status).where(CommerceOrder.id == order_id)) is CommerceOrderStatus.PAID
            assert db.scalar(select(CommercePayment.status).where(CommercePayment.payment_reference == reference)) is CommercePaymentStatus.PAID
            assert db.scalar(select(func.count()).select_from(RentalEntitlement).where(RentalEntitlement.order_id == order_id)) == 1
    finally:
        with Session(engine) as db:
            flags = db.get(CommerceManualMethodSettings, 1)
            if flags is not None:
                flags.dana_enabled = False
                db.commit()
        engine.dispose()
