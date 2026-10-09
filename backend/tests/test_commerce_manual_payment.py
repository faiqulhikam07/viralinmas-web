import os
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")
from sqlalchemy import MetaData, create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
import pytest
from app.core.config import settings
from app.models import (AdminRole, AdminUser, AuditLog, CommerceManualPayment, CommerceManualMethodSettings, CommerceOrder, CommerceOrderItem, CommerceOrderStatus, CommercePayment, CommercePaymentStatus, CommercePurchase, Customer, Product, ProductOffer, ProductPlan, RentalEntitlement)
from app.services.commerce_manual_payment_service import ManualPaymentConflict, create_manual_checkout, decide, submit_proof
PNG = b"\x89PNG\r\n\x1a\nsampleIEND\x00\x00\x00\x00"

def make_session():
    engine=create_engine("sqlite+pysqlite://", connect_args={"check_same_thread":False}, poolclass=StaticPool)
    md=MetaData()
    for model in (AdminUser,AuditLog,Customer,Product,ProductPlan,ProductOffer,CommerceOrder,CommerceOrderItem,CommercePayment,CommerceManualPayment,CommerceManualMethodSettings,CommercePurchase,RentalEntitlement): model.__table__.to_metadata(md)
    md.create_all(engine)
    db=Session(engine)
    db.add(CommerceManualMethodSettings(id=1,qris_enabled=True,dana_enabled=True))
    db.commit()
    return db

def seed(db):
    customer=Customer(telegram_user_id=99112233,telegram_username="manual_customer",is_active=True); product=Product(slug="manual-product",name="Manual Product",is_active=True); db.add_all([customer,product]); db.flush(); plan=ProductPlan(product_id=product.id,code="PRO",slug="pro",name="Pro",is_active=True); db.add(plan); db.flush(); offer=ProductOffer(plan_id=plan.id,slug="manual-30",name="Manual 30 Hari",offer_type="rental",duration_days=30,price=125000,is_active=True); db.add(offer); db.commit(); return customer

@pytest.fixture(autouse=True)
def config(monkeypatch):
    monkeypatch.setattr(settings,"commerce_manual_allowed_offers","manual-product:manual-30"); monkeypatch.setattr(settings,"commerce_manual_qris_instructions","Bayar ke QRIS terkonfigurasi"); monkeypatch.setattr(settings,"commerce_manual_qris_image_url","https://example.com/qris.png"); monkeypatch.setattr(settings,"commerce_manual_dana_instructions","Bayar ke DANA terkonfigurasi")

def create(db, customer, method="QRIS", request_id="manual-request-123"):
    return create_manual_checkout(db,customer=customer,product_slug="manual-product",offer_slug="manual-30",request_id=request_id,method=method)

def test_manual_checkout_allowlist_and_replay():
    with make_session() as db:
        customer=seed(db); settings.commerce_manual_allowed_offers=""
        with pytest.raises(ManualPaymentConflict): create(db,customer)
        settings.commerce_manual_allowed_offers="manual-product:manual-30"; first=create(db,customer); second=create(db,customer)
        assert first.payment.status is CommercePaymentStatus.PENDING and first.payment.provider_code=="MANUAL_QRIS" and second.replayed is True
        assert db.scalar(select(func.count()).select_from(CommercePayment))==1 and db.scalar(select(func.count()).select_from(CommerceManualPayment))==1
        with pytest.raises(ManualPaymentConflict): create(db,customer,"DANA")

def test_same_request_cannot_buy_a_different_offer_or_create_another_active_payment():
    with make_session() as db:
        customer = seed(db)
        create(db, customer)
        plan = db.scalar(select(ProductPlan).where(ProductPlan.slug == "pro"))
        db.add(ProductOffer(plan_id=plan.id, slug="manual-60", name="Manual 60 Hari",
                            offer_type="rental", duration_days=60, price=200000, is_active=True))
        db.commit()
        settings.commerce_manual_allowed_offers = "manual-product:manual-30,manual-product:manual-60"
        with pytest.raises(ManualPaymentConflict, match="request_id"):
            create_manual_checkout(db, customer=customer, product_slug="manual-product",
                                   offer_slug="manual-60", request_id="manual-request-123", method="QRIS")
        assert db.scalar(select(func.count()).select_from(CommercePayment)) == 1

def test_proof_ownership_validation_and_reject():
    with make_session() as db:
        customer=seed(db); result=create(db,customer); other=Customer(telegram_user_id=44889911,is_active=True); db.add(other); db.commit()
        with pytest.raises(Exception): submit_proof(db,customer_id=other.id,reference=result.payment.payment_reference,content=PNG,mime="image/png")
        with pytest.raises(ManualPaymentConflict): submit_proof(db,customer_id=customer.id,reference=result.payment.payment_reference,content=b"fake",mime="image/png")
        submit_proof(db,customer_id=customer.id,reference=result.payment.payment_reference,content=PNG,mime="image/png"); owner=AdminUser(username="manual-owner",password_hash="test",role=AdminRole.OWNER); db.add(owner); db.commit(); record=decide(db,reference=result.payment.payment_reference,owner=owner,approve=False,reason="Bukti tidak sesuai")
        assert record.review_status=="REJECTED" and db.scalar(select(CommercePayment.status).where(CommercePayment.id==result.payment.id)) is CommercePaymentStatus.FAILED and db.scalar(select(CommerceOrder.status).where(CommerceOrder.id==result.order.id)) is CommerceOrderStatus.AWAITING_PAYMENT and db.scalar(select(func.count()).select_from(RentalEntitlement))==0
        assert decide(db,reference=result.payment.payment_reference,owner=owner,approve=False,reason="Bukti tidak sesuai").review_status=="REJECTED"

def test_switch_off_rejects_new_checkout_without_blocking_pending_review():
    with make_session() as db:
        customer=seed(db)
        pending=create(db,customer,"QRIS","pending-before-off")
        row=db.get(CommerceManualMethodSettings,1)
        row.qris_enabled=False
        db.commit()
        with pytest.raises(ManualPaymentConflict,match="tidak tersedia"):
            create(db,customer,"QRIS","new-after-off")
        dana=create(db,customer,"DANA","new-dana-after-off")
        assert dana.payment.provider_code=="MANUAL_DANA"
        assert pending.payment.status is CommercePaymentStatus.PENDING
        submit_proof(db,customer_id=customer.id,reference=pending.payment.payment_reference,content=PNG,mime="image/png")
        owner=AdminUser(username="manual-owner",password_hash="test",role=AdminRole.OWNER)
        db.add(owner); db.commit()
        decide(db,reference=pending.payment.payment_reference,owner=owner,approve=True,reason="Bukti cocok")
        assert db.scalar(select(CommercePayment.status).where(CommercePayment.id==pending.payment.id)) is CommercePaymentStatus.PAID
        assert db.scalar(select(func.count()).select_from(RentalEntitlement))==1


def test_approval_replay_materializes_entitlement_once():
    with make_session() as db:
        customer=seed(db); result=create(db,customer,"DANA","approval-request-123"); submit_proof(db,customer_id=customer.id,reference=result.payment.payment_reference,content=PNG,mime="image/png"); owner=AdminUser(username="manual-owner",password_hash="test",role=AdminRole.OWNER); db.add(owner); db.commit()
        assert decide(db,reference=result.payment.payment_reference,owner=owner,approve=True,reason="Bukti cocok").review_status=="APPROVED"; assert decide(db,reference=result.payment.payment_reference,owner=owner,approve=True,reason="Bukti cocok").review_status=="APPROVED"; assert db.scalar(select(CommercePayment.status).where(CommercePayment.id==result.payment.id)) is CommercePaymentStatus.PAID and db.scalar(select(CommerceOrder.status).where(CommerceOrder.id==result.order.id)) is CommerceOrderStatus.PAID and db.scalar(select(func.count()).select_from(RentalEntitlement))==1


def test_manual_methods_public_preview_follows_global_owner_flags():
    from fastapi.testclient import TestClient
    from app.main import app
    from app.db.session import get_db
    with make_session() as db:
        seed(db)
        old = app.dependency_overrides.copy()
        app.dependency_overrides[get_db] = lambda: db
        try:
            client = TestClient(app)
            path="/api/v1/checkout/manual-methods?product_slug=manual-product&offer_slug=manual-30"
            assert client.get(path).json()["data"]["methods"] == ["QRIS", "DANA"]
            row=db.get(CommerceManualMethodSettings,1)
            row.qris_enabled=False
            db.commit()
            assert client.get(path).json()["data"]["methods"] == ["DANA"]
            assert client.get(path.replace("manual-30","missing")).json()["data"]["methods"] == []
        finally:
            app.dependency_overrides.clear()
            app.dependency_overrides.update(old)


def test_new_global_methods_fail_closed_until_owner_enables():
    with make_session() as db:
        customer=seed(db)
        row=db.get(CommerceManualMethodSettings,1)
        row.qris_enabled=False
        row.dana_enabled=False
        db.commit()
        with pytest.raises(ManualPaymentConflict,match="tidak tersedia"):
            create(db,customer,"DANA","off-start")
        with pytest.raises(ManualPaymentConflict,match="tidak tersedia"):
            create(db,customer,"QRIS","off-qris")
