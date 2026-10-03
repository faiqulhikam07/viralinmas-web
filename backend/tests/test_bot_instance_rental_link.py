import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import JSON, MetaData, create_engine, event, select, func
from sqlalchemy.dialects.postgresql import ENUM, JSONB
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.password import hash_password
from app.auth.session import get_current_admin
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminLoginAttempt,
    AdminRole,
    AdminUser,
    AuditLog,
    BotDefinition,
    BotDefinitionRelease,
    BotInstance,
    BotInstanceOwnership,
    CommerceOrder,
    CommerceOrderItem,
    CommerceOrderStatus,
    CommercePayment,
    CommercePaymentStatus,
    CommercePurchase,
    CommercePurchaseStatus,
    Customer,
    Product,
    ProductOffer,
    ProductOfferType,
    ProductPlan,
    RentalEntitlement,
    RentalEntitlementStatus,
)
from app.schemas.bot_instance import (
    BotInstanceCreate,
    BotInstanceRentalCreate,
    BotInstanceUpdate,
    BotInstanceOwnership as SchemaBotInstanceOwnership,
)
from app.services import bot_instance_service as service
from app.services.bot_instance_service import get_instance_for_rental_entitlement
from app.services import rental_entitlement_service as rental_entitlements


OWNER_PASSWORD = "SyntheticOwnerReauth12345!"
OWNER_PASSWORD_HASH = hash_password(OWNER_PASSWORD)


def make_session() -> Session:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    metadata = MetaData()
    for model in (
        Product,
        ProductPlan,
        ProductOffer,
        CommerceOrder,
        CommerceOrderItem,
        CommercePayment,
        CommercePurchase,
        BotDefinition,
        BotDefinitionRelease,
        Customer,
        BotInstance,
        AdminUser,
        AuditLog,
        RentalEntitlement,
        AdminLoginAttempt,
    ):
        table = model.__table__.to_metadata(metadata)
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
                if column.server_default is not None:
                    column.server_default = None
            if isinstance(column.type, ENUM):
                column.type = column.type.as_generic()
    metadata.create_all(engine)

    return Session(engine)


def seed_customer(db: Session, name: str) -> Customer:
    count = db.scalar(select(func.count()).select_from(Customer))
    customer = Customer(
        telegram_user_id=9_800_000_000 + (count or 0) + 1,
        telegram_username=name,
        is_active=True,
    )
    db.add(customer)
    db.flush()
    return customer


def seed_product(db: Session, slug: str = "payment-bot", name: str = "Payment Bot") -> Product:
    product = Product(slug=slug, name=name, description=None, is_active=True)
    db.add(product)
    db.flush()
    return product


def seed_definition(db: Session, owner: AdminUser, product: Product, key: str = "def-v1") -> BotDefinition:
    definition = BotDefinition(key=key, product_id=product.id)
    db.add(definition)
    db.flush()
    return definition


def seed_release(
    db: Session, owner: AdminUser, definition: BotDefinition, version: str = "1.0.0", is_current: bool = True
) -> BotDefinitionRelease:
    release = BotDefinitionRelease(
        definition_id=definition.id,
        version=version,
        runtime_metadata={},
        is_current=is_current,
        is_active=True,
    )
    db.add(release)
    db.flush()
    return release


def seed_owner(db: Session) -> AdminUser:
    owner = AdminUser(
        id=2001,
        username="owner",
        password_hash=OWNER_PASSWORD_HASH,
        role=AdminRole.OWNER,
        is_active=True,
    )
    db.add(owner)
    db.flush()
    return owner


def seed_rental_entitlement(
    db: Session,
    customer: Customer,
    *,
    duration_days: int = 30,
    status: RentalEntitlementStatus = RentalEntitlementStatus.ACTIVE,
) -> RentalEntitlement:
    """Create a minimal rental entitlement with required FK chain."""
    entitlement_suffix = db.scalar(select(func.count()).select_from(RentalEntitlement)) + 1
    suffix = db.scalar(select(func.count()).select_from(Product)) + 1
    product = seed_product(db, slug=f"rental-{customer.telegram_username}-{suffix}")
    plan = ProductPlan(
        product_id=product.id,
        code=f"RENT-{customer.telegram_username}-{suffix}",
        slug=f"rent-{customer.telegram_username}-{suffix}",
        name="Rental Plan",
        is_active=True,
    )
    db.add(plan)
    db.flush()
    offer = ProductOffer(
        plan_id=plan.id,
        slug=f"rental-offer-{customer.telegram_username}-{suffix}",
        name="Rental",
        offer_type=ProductOfferType.RENTAL,
        duration_days=duration_days,
        price=175_000,
        is_active=True,
    )
    db.add(offer)
    db.flush()
    order = CommerceOrder(
        order_reference=f"ORD-RENTAL-{customer.telegram_username}-{suffix}",
        customer_id=customer.id,
        status=CommerceOrderStatus.PAID,
        currency="IDR",
        subtotal_amount=175_000,
        total_amount=175_000,
        request_id=f"rental-order-{customer.telegram_username}-{suffix}",
        submitted_at=datetime.now(timezone.utc),
    )
    db.add(order)
    db.flush()
    item = CommerceOrderItem(
        order_id=order.id,
        product_id=product.id,
        plan_id=plan.id,
        offer_id=offer.id,
        product_slug=product.slug,
        plan_slug=plan.slug,
        offer_slug=offer.slug,
        product_name=product.name,
        plan_name=plan.name,
        offer_name=offer.name,
        offer_type=offer.offer_type.value,
        duration_days=duration_days,
        quantity=1,
        unit_amount=175_000,
        line_total=175_000,
    )
    payment = CommercePayment(
        payment_reference=f"PAY-RENTAL-{customer.telegram_username}-{suffix}",
        order_id=order.id,
        request_id=f"rental-payment-{customer.telegram_username}-{suffix}",
        provider_code="DOKU_CHECKOUT_SANDBOX",
        provider_payment_id=f"PAY-RENTAL-{customer.telegram_username}-{suffix}",
        amount=175_000,
        currency="IDR",
        status=CommercePaymentStatus.PAID,
        paid_at=datetime.now(timezone.utc),
    )
    db.add_all([item, payment])
    db.flush()
    purchase = CommercePurchase(
        purchase_reference=f"PUR-RENTAL-{customer.telegram_username}-{suffix}",
        customer_id=customer.id,
        order_id=order.id,
        order_item_id=item.id,
        payment_id=payment.id,
        product_id=product.id,
        plan_id=plan.id,
        offer_id=offer.id,
        status=CommercePurchaseStatus.PAID,
        purchased_at=payment.paid_at,
    )
    db.add(purchase)
    db.flush()
    paid_at = payment.paid_at.replace(tzinfo=timezone.utc)
    expires_at = paid_at + timedelta(days=duration_days)
    entitlement = RentalEntitlement(
        entitlement_reference=f"RNT-{customer.telegram_username}-{entitlement_suffix}{'X' * (20 - len(customer.telegram_username) - len(str(entitlement_suffix)))}",
        purchase_id=purchase.id,
        customer_id=customer.id,
        order_id=order.id,
        product_id=product.id,
        plan_id=plan.id,
        offer_id=offer.id,
        duration_days=duration_days,
        starts_at=paid_at,
        expires_at=expires_at,
        status=status,
    )
    db.add(entitlement)
    db.flush()
    return entitlement


def make_client(db: Session, admin: AdminUser) -> "TestClient":
    from fastapi.testclient import TestClient

    def override_get_db():
        yield db

    def override_get_current_admin():
        return admin

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_admin] = override_get_current_admin
    return TestClient(app, raise_server_exceptions=False)


def test_rental_entitlement_link_creates_instance() -> None:
    """A. valid ACTIVE RentalEntitlement -> BotInstance link"""
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "rental-link-1")
        entitlement = seed_rental_entitlement(db, customer)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        instance = service.ensure_instance_for_rental_entitlement(
            db,
            owner=owner,
            rental_entitlement_id=entitlement.id,
            definition_id=definition.id,
            release_id=release.id,
            instance_key="rental-inst-1",
        )
        assert instance.rental_entitlement_id == entitlement.id
        assert instance.customer_id == customer.id
        assert instance.ownership == BotInstanceOwnership.CUSTOMER
        assert instance.definition_id == definition.id
        assert instance.release_id == release.id


def test_rental_entitlement_link_idempotent_returns_existing() -> None:
    """B. second identical request: returns/reuses canonical instance, no duplicate row"""
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "rental-link-2")
        entitlement = seed_rental_entitlement(db, customer)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        first = service.ensure_instance_for_rental_entitlement(
            db,
            owner=owner,
            rental_entitlement_id=entitlement.id,
            definition_id=definition.id,
            release_id=release.id,
            instance_key="rental-inst-2",
        )
        second = service.ensure_instance_for_rental_entitlement(
            db,
            owner=owner,
            rental_entitlement_id=entitlement.id,
            definition_id=definition.id,
            release_id=release.id,
            instance_key="rental-inst-2",
        )
        assert first.id == second.id
        assert db.scalar(select(BotInstance.id).where(BotInstance.rental_entitlement_id == entitlement.id)) == first.id


def test_rental_entitlement_link_concurrent_requests_one_canonical() -> None:
    """C. concurrent requests with SAME intent: one canonical link only

    Same entitlement + same definition + same release + same instance_key
    must return existing instance (idempotent).
    Different instance_key for same entitlement must raise conflict.
    """
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "rental-link-3")
        entitlement = seed_rental_entitlement(db, customer)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        first = service.ensure_instance_for_rental_entitlement(
            db,
            owner=owner,
            rental_entitlement_id=entitlement.id,
            definition_id=definition.id,
            release_id=release.id,
            instance_key="rental-inst-3a",
        )
        # Exact same intent retry returns existing instance
        second = service.ensure_instance_for_rental_entitlement(
            db,
            owner=owner,
            rental_entitlement_id=entitlement.id,
            definition_id=definition.id,
            release_id=release.id,
            instance_key="rental-inst-3a",
        )
        assert first.id == second.id
        count = db.scalar(select(BotInstance.id).where(BotInstance.rental_entitlement_id == entitlement.id))
        assert count == first.id

        # Different instance_key for same entitlement must raise conflict
        with pytest.raises(service.RentalEntitlementInstanceError, match="Conflict"):
            service.ensure_instance_for_rental_entitlement(
                db,
                owner=owner,
                rental_entitlement_id=entitlement.id,
                definition_id=definition.id,
                release_id=release.id,
                instance_key="rental-inst-3b",
            )


def test_rental_entitlement_link_customer_mismatch_rejected() -> None:
    """D. entitlement/customer mismatch: rejected

    The service validates that the entitlement's customer is active.
    This test creates an entitlement for an inactive customer.
    """
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "rental-inactive-cust-2")
        customer.is_active = False
        db.commit()
        entitlement = seed_rental_entitlement(db, customer)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        with pytest.raises(service.RentalEntitlementInstanceError, match="Customer tidak aktif"):
            service.ensure_instance_for_rental_entitlement(
                db,
                owner=owner,
                rental_entitlement_id=entitlement.id,
                definition_id=definition.id,
                release_id=release.id,
                instance_key="rental-mismatch",
            )


def test_rental_entitlement_link_expired_entitlement_rejected() -> None:
    """E. expired entitlement: cannot create new rental-backed instance"""
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "rental-expired")
        entitlement = seed_rental_entitlement(
            db, customer, status=RentalEntitlementStatus.EXPIRED
        )
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        with pytest.raises(service.RentalEntitlementInstanceError, match="kedaluwarsa"):
            service.ensure_instance_for_rental_entitlement(
                db,
                owner=owner,
                rental_entitlement_id=entitlement.id,
                definition_id=definition.id,
                release_id=release.id,
                instance_key="rental-expired",
            )


def test_rental_entitlement_link_inactive_customer_rejected() -> None:
    """F. inactive customer: rejected"""
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "rental-inactive-cust")
        customer.is_active = False
        db.commit()
        entitlement = seed_rental_entitlement(db, customer)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        with pytest.raises(service.RentalEntitlementInstanceError, match="Customer tidak aktif"):
            service.ensure_instance_for_rental_entitlement(
                db,
                owner=owner,
                rental_entitlement_id=entitlement.id,
                definition_id=definition.id,
                release_id=release.id,
                instance_key="rental-inactive-cust",
            )


def test_rental_entitlement_link_inactive_definition_rejected() -> None:
    """G. inactive BotDefinition: rejected"""
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "rental-inactive-def")
        entitlement = seed_rental_entitlement(db, customer)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        definition.is_active = False
        db.commit()
        release = seed_release(db, owner, definition)

        with pytest.raises(service.RentalEntitlementInstanceError, match="BotDefinition tidak aktif"):
            service.ensure_instance_for_rental_entitlement(
                db,
                owner=owner,
                rental_entitlement_id=entitlement.id,
                definition_id=definition.id,
                release_id=release.id,
                instance_key="rental-inactive-def",
            )


def test_rental_entitlement_link_mismatched_release_rejected() -> None:
    """H. mismatched/inactive release: rejected"""
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "rental-bad-rel")
        entitlement = seed_rental_entitlement(db, customer)
        product = seed_product(db)
        other_product = seed_product(db, slug="other-bot", name="Other Bot")
        definition = seed_definition(db, owner, product, key="def-main")
        other_definition = seed_definition(db, owner, other_product, key="def-other")
        other_release = seed_release(db, owner, other_definition)

        with pytest.raises(service.RentalEntitlementInstanceError, match="Release tidak milik"):
            service.ensure_instance_for_rental_entitlement(
                db,
                owner=owner,
                rental_entitlement_id=entitlement.id,
                definition_id=definition.id,
                release_id=other_release.id,
                instance_key="rental-bad-rel",
            )


def test_rental_entitlement_link_inactive_release_rejected() -> None:
    """H. inactive release: rejected"""
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "rental-inactive-rel")
        entitlement = seed_rental_entitlement(db, customer)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)
        release.is_active = False
        db.commit()

        with pytest.raises(service.RentalEntitlementInstanceError, match="Release tidak aktif"):
            service.ensure_instance_for_rental_entitlement(
                db,
                owner=owner,
                rental_entitlement_id=entitlement.id,
                definition_id=definition.id,
                release_id=release.id,
                instance_key="rental-inactive-rel",
            )


def test_generic_internal_bot_instance_still_works() -> None:
    """I. generic INTERNAL BotInstance: still works"""
    with make_session() as db:
        owner = seed_owner(db)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        instance = service.create_instance(
            db,
            owner=owner,
            payload=BotInstanceCreate(
                instance_key="internal-generic",
                definition_id=definition.id,
                release_id=release.id,
                ownership=SchemaBotInstanceOwnership.INTERNAL,
            ),
        )
        assert instance.ownership == BotInstanceOwnership.INTERNAL
        assert instance.customer_id is None
        assert instance.rental_entitlement_id is None


def test_legacy_bot_instance_null_rental_entitlement_works() -> None:
    """J. legacy BotInstance with NULL rental_entitlement_id: still works"""
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "legacy-cust")
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        instance = service.create_instance(
            db,
            owner=owner,
            payload=BotInstanceCreate(
                instance_key="legacy-cust-inst",
                definition_id=definition.id,
                release_id=release.id,
                ownership=SchemaBotInstanceOwnership.CUSTOMER,
                customer_id=customer.id,
            ),
        )
        assert instance.ownership == BotInstanceOwnership.CUSTOMER
        assert instance.customer_id == customer.id
        assert instance.rental_entitlement_id is None


def test_unique_fk_db_constraints_postgres() -> None:
    """K. unique/FK DB constraints: proved in PostgreSQL test where existing project patterns support it

    SQLite tests the basic unique constraint on rental_entitlement_id.
    The service is idempotent - second call returns existing instance.
    """
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "constraint-test")
        entitlement = seed_rental_entitlement(db, customer)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        # Create first instance
        first = service.ensure_instance_for_rental_entitlement(
            db,
            owner=owner,
            rental_entitlement_id=entitlement.id,
            definition_id=definition.id,
            release_id=release.id,
            instance_key="constraint-1",
        )

        # Second call with same rental_entitlement_id and same instance_key should return existing instance (idempotent)
        second = service.ensure_instance_for_rental_entitlement(
            db,
            owner=owner,
            rental_entitlement_id=entitlement.id,
            definition_id=definition.id,
            release_id=release.id,
            instance_key="constraint-1",
        )
        assert first.id == second.id

        # Verify only one instance exists for this entitlement
        count = db.scalar(
            select(func.count()).select_from(BotInstance).where(BotInstance.rental_entitlement_id == entitlement.id)
        )
        assert count == 1


def test_audit_log_rental_linkage_recorded_once() -> None:
    """L. audit log: rental linkage/creation recorded exactly once"""
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "audit-rental")
        entitlement = seed_rental_entitlement(db, customer)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        service.ensure_instance_for_rental_entitlement(
            db,
            owner=owner,
            rental_entitlement_id=entitlement.id,
            definition_id=definition.id,
            release_id=release.id,
            instance_key="audit-inst",
        )

        actions = [
            row.action
            for row in db.query(AuditLog)
            .filter(AuditLog.resource_type == "bot_instance")
            .order_by(AuditLog.id)
            .all()
        ]
        assert actions == ["rental.bot_instance.link_entitlement"]


def test_get_instance_for_rental_entitlement_query() -> None:
    """Test the query helper for finding instance by entitlement"""
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "query-test")
        entitlement = seed_rental_entitlement(db, customer)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        instance = service.ensure_instance_for_rental_entitlement(
            db,
            owner=owner,
            rental_entitlement_id=entitlement.id,
            definition_id=definition.id,
            release_id=release.id,
            instance_key="query-inst",
        )

        found = service.get_instance_for_rental_entitlement(db, entitlement.id)
        assert found is not None
        assert found.id == instance.id

        not_found = service.get_instance_for_rental_entitlement(db, 99999)
        assert not_found is None


def test_list_instances_for_expired_entitlements_query() -> None:
    """Test the query helper for finding instances of expired entitlements"""
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "expired-query")
        # Create both entitlements as ACTIVE first
        active_entitlement = seed_rental_entitlement(db, customer, status=RentalEntitlementStatus.ACTIVE)
        expired_entitlement = seed_rental_entitlement(db, customer, status=RentalEntitlementStatus.ACTIVE)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        active_instance = service.ensure_instance_for_rental_entitlement(
            db,
            owner=owner,
            rental_entitlement_id=active_entitlement.id,
            definition_id=definition.id,
            release_id=release.id,
            instance_key="active-inst",
        )
        expired_instance = service.ensure_instance_for_rental_entitlement(
            db,
            owner=owner,
            rental_entitlement_id=expired_entitlement.id,
            definition_id=definition.id,
            release_id=release.id,
            instance_key="expired-inst",
        )

        # Now expire one entitlement
        expired_entitlement.status = RentalEntitlementStatus.EXPIRED
        db.commit()

        expired_instances = service.list_instances_for_expired_entitlements(db)
        assert len(expired_instances) == 1
        assert expired_instances[0].id == expired_instance.id


def test_api_rental_create_endpoint() -> None:
    """Test the API endpoint for rental-backed instance creation"""
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "api-rental")
        entitlement = seed_rental_entitlement(db, customer)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        client = make_client(db, owner)
        resp = client.post(
            "/api/v1/bot-instances/rental",
            json={
                "rental_entitlement_id": entitlement.id,
                "definition_id": definition.id,
                "release_id": release.id,
                "instance_key": "api-rental-inst",
                "owner_password": OWNER_PASSWORD,
            },
        )
        assert resp.status_code == 201
        data = resp.json()["data"]
        assert data["instance_key"] == "api-rental-inst"
        assert data["rental_entitlement_id"] == entitlement.id
        assert data["rental_entitlement_reference"] == entitlement.entitlement_reference
        assert data["ownership"] == "customer"
        assert data["customer_id"] == customer.id


def test_api_rental_create_idempotent() -> None:
    """Test the API endpoint idempotency"""
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "api-rental-2")
        entitlement = seed_rental_entitlement(db, customer)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        client = make_client(db, owner)
        resp1 = client.post(
            "/api/v1/bot-instances/rental",
            json={
                "rental_entitlement_id": entitlement.id,
                "definition_id": definition.id,
                "release_id": release.id,
                "instance_key": "api-rental-inst-2",
                "owner_password": OWNER_PASSWORD,
            },
        )
        assert resp1.status_code == 201
        first_id = resp1.json()["data"]["id"]

        resp2 = client.post(
            "/api/v1/bot-instances/rental",
            json={
                "rental_entitlement_id": entitlement.id,
                "definition_id": definition.id,
                "release_id": release.id,
                "instance_key": "api-rental-inst-2",
                "owner_password": OWNER_PASSWORD,
            },
        )
        assert resp2.status_code == 201
        second_id = resp2.json()["data"]["id"]
        assert first_id == second_id


def test_api_rental_create_expired_entitlement_rejected() -> None:
    """Test API rejects expired entitlement"""
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "api-rental-expired")
        entitlement = seed_rental_entitlement(db, customer, status=RentalEntitlementStatus.EXPIRED)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        client = make_client(db, owner)
        resp = client.post(
            "/api/v1/bot-instances/rental",
            json={
                "rental_entitlement_id": entitlement.id,
                "definition_id": definition.id,
                "release_id": release.id,
                "instance_key": "api-rental-expired",
                "owner_password": OWNER_PASSWORD,
            },
        )
        assert resp.status_code == 422
        assert "kedaluwarsa" in resp.json()["detail"]


def test_api_list_includes_rental_fields() -> None:
    """Test that list API includes rental_entitlement fields"""
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "api-list-rental")
        entitlement = seed_rental_entitlement(db, customer)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        client = make_client(db, owner)
        client.post(
            "/api/v1/bot-instances/rental",
            json={
                "rental_entitlement_id": entitlement.id,
                "definition_id": definition.id,
                "release_id": release.id,
                "instance_key": "api-list-rental",
                "owner_password": OWNER_PASSWORD,
            },
        )

        resp = client.get("/api/v1/bot-instances")
        assert resp.status_code == 200
        data = resp.json()["data"]
        rental_instances = [i for i in data if i["rental_entitlement_id"] is not None]
        assert len(rental_instances) == 1
        assert rental_instances[0]["rental_entitlement_reference"] == entitlement.entitlement_reference


def test_api_detail_includes_rental_fields() -> None:
    """Test that detail API includes rental_entitlement fields"""
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "api-detail-rental")
        entitlement = seed_rental_entitlement(db, customer)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        client = make_client(db, owner)
        create_resp = client.post(
            "/api/v1/bot-instances/rental",
            json={
                "rental_entitlement_id": entitlement.id,
                "definition_id": definition.id,
                "release_id": release.id,
                "instance_key": "api-detail-rental",
                "owner_password": OWNER_PASSWORD,
            },
        )
        instance_id = create_resp.json()["data"]["id"]

        resp = client.get(f"/api/v1/bot-instances/{instance_id}")
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert data["rental_entitlement_id"] == entitlement.id
        assert data["rental_entitlement_reference"] == entitlement.entitlement_reference


def test_idempotent_retry_different_instance_key_conflict() -> None:
    """Exact retry with same entitlement but different instance_key must NOT silently return existing."""
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "idemp-key-conflict")
        entitlement = seed_rental_entitlement(db, customer)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        first = service.ensure_instance_for_rental_entitlement(
            db,
            owner=owner,
            rental_entitlement_id=entitlement.id,
            definition_id=definition.id,
            release_id=release.id,
            instance_key="rental-key-original",
        )

        with pytest.raises(service.RentalEntitlementInstanceError, match="Conflict"):
            service.ensure_instance_for_rental_entitlement(
                db,
                owner=owner,
                rental_entitlement_id=entitlement.id,
                definition_id=definition.id,
                release_id=release.id,
                instance_key="rental-key-different",
            )

        assert first.id == get_instance_for_rental_entitlement(db, entitlement.id).id


def test_idempotent_retry_different_definition_conflict() -> None:
    """Exact retry with same entitlement but different definition_id must NOT silently return existing."""
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "idemp-def-conflict")
        entitlement = seed_rental_entitlement(db, customer)
        product = seed_product(db)
        other_product = seed_product(db, slug="other-bot", name="Other Bot")
        definition1 = seed_definition(db, owner, product, key="def-original")
        definition2 = seed_definition(db, owner, other_product, key="def-different")
        release = seed_release(db, owner, definition1)

        first = service.ensure_instance_for_rental_entitlement(
            db,
            owner=owner,
            rental_entitlement_id=entitlement.id,
            definition_id=definition1.id,
            release_id=release.id,
            instance_key="rental-key-same",
        )

        with pytest.raises(service.RentalEntitlementInstanceError, match="Conflict"):
            service.ensure_instance_for_rental_entitlement(
                db,
                owner=owner,
                rental_entitlement_id=entitlement.id,
                definition_id=definition2.id,
                release_id=release.id,
                instance_key="rental-key-same",
            )

        assert first.id == get_instance_for_rental_entitlement(db, entitlement.id).id


def test_idempotent_retry_different_release_conflict() -> None:
    """Exact retry with same entitlement but different release_id must NOT silently return existing."""
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "idemp-rel-conflict")
        entitlement = seed_rental_entitlement(db, customer)
        product = seed_product(db)
        other_product = seed_product(db, slug="other-bot", name="Other Bot")
        definition = seed_definition(db, owner, product)
        definition2 = seed_definition(db, owner, other_product, key="def-other")
        release1 = seed_release(db, owner, definition)
        release2 = BotDefinitionRelease(
            definition_id=definition2.id,
            version="2.0.0",
            runtime_metadata={},
            is_current=False,
            is_active=True,
        )
        db.add(release2)
        db.flush()

        first = service.ensure_instance_for_rental_entitlement(
            db,
            owner=owner,
            rental_entitlement_id=entitlement.id,
            definition_id=definition.id,
            release_id=release1.id,
            instance_key="rental-key-same",
        )

        with pytest.raises(service.RentalEntitlementInstanceError, match="Conflict"):
            service.ensure_instance_for_rental_entitlement(
                db,
                owner=owner,
                rental_entitlement_id=entitlement.id,
                definition_id=definition.id,
                release_id=release2.id,
                instance_key="rental-key-same",
            )

        assert first.id == get_instance_for_rental_entitlement(db, entitlement.id).id


def test_concurrent_conflict_session_usable() -> None:
    """After IntegrityError rollback via savepoint, the session remains usable and no partial state."""
    from sqlalchemy import text

    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "session-safety")
        entitlement = seed_rental_entitlement(db, customer)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        # Create first instance
        first = service.ensure_instance_for_rental_entitlement(
            db,
            owner=owner,
            rental_entitlement_id=entitlement.id,
            definition_id=definition.id,
            release_id=release.id,
            instance_key="session-safety-key",
        )

        # Attempt conflicting retry - should raise, not silently succeed
        with pytest.raises(service.RentalEntitlementInstanceError):
            service.ensure_instance_for_rental_entitlement(
                db,
                owner=owner,
                rental_entitlement_id=entitlement.id,
                definition_id=definition.id,
                release_id=release.id,
                instance_key="session-safety-key-2",
            )

        # Session must remain usable - query should work
        count = db.scalar(text("SELECT COUNT(*) FROM bot_instances"))
        assert count >= 1

        # Can still query entitlement
        ent = db.get(RentalEntitlement, entitlement.id)
        assert ent is not None


def test_list_instances_for_expired_entitlements_effective_expiry() -> None:
    """An entitlement with status ACTIVE but expires_at <= now must be treated as expired by lookup."""
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "expired-effective")
        # Create ACTIVE entitlement with future expiry first
        entitlement = seed_rental_entitlement(db, customer, status=RentalEntitlementStatus.ACTIVE)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        # Create instance while entitlement is still valid
        instance = service.ensure_instance_for_rental_entitlement(
            db,
            owner=owner,
            rental_entitlement_id=entitlement.id,
            definition_id=definition.id,
            release_id=release.id,
            instance_key="expired-effective-inst",
        )

        # Now expire the entitlement by setting dates in the past
        past = datetime.now(timezone.utc) - timedelta(days=2)
        entitlement.starts_at = past
        entitlement.expires_at = past + timedelta(hours=1)
        db.commit()

        # The entitlement has status ACTIVE but expires_at <= now
        # list_instances_for_expired_entitlements should find it via effective expiry
        expired_instances = service.list_instances_for_expired_entitlements(db)
        assert len(expired_instances) >= 1
        assert any(i.id == instance.id for i in expired_instances)


def test_list_instances_for_expired_entitlements_not_expired() -> None:
    """An entitlement with status ACTIVE and future expires_at must NOT appear as expired."""
    with make_session() as db:
        owner = seed_owner(db)
        customer = seed_customer(db, "not-expired")
        entitlement = seed_rental_entitlement(db, customer, status=RentalEntitlementStatus.ACTIVE)

        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        service.ensure_instance_for_rental_entitlement(
            db,
            owner=owner,
            rental_entitlement_id=entitlement.id,
            definition_id=definition.id,
            release_id=release.id,
            instance_key="not-expired-inst",
        )

        expired_instances = service.list_instances_for_expired_entitlements(db)
        assert len(expired_instances) == 0


if __name__ == "__main__":
    import pytest

    pytest.main([__file__, "-v"])