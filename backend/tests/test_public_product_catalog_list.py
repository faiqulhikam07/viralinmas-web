import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault(
    "DATABASE_URL",
    "sqlite+pysqlite:///:memory:",
)

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.session import get_db
from app.main import app
from app.models import (
    Capability,
    PlanCapability,
    Product,
    ProductOffer,
    ProductPlan,
)
from app.services.product_catalog_service import seed_payment_bot_catalog


def make_session() -> Session:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Product.metadata.create_all(
        engine,
        tables=[
            Product.__table__,
            ProductPlan.__table__,
            Capability.__table__,
            PlanCapability.__table__,
            ProductOffer.__table__,
        ],
    )

    return Session(engine)


def make_client(db: Session) -> TestClient:
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db

    return TestClient(app)


def seed_product(
    db: Session,
    *,
    slug: str,
    name: str,
    is_active: bool = True,
) -> Product:
    product = Product(
        slug=slug,
        name=name,
        description=f"{name} description",
        is_active=is_active,
    )
    db.add(product)
    db.commit()
    return product


def seed_plan(
    db: Session,
    product: Product,
    *,
    code: str = "BASIC",
    is_active: bool = True,
) -> ProductPlan:
    plan = ProductPlan(
        product_id=product.id,
        code=code,
        slug=code.lower(),
        name=f"{code} plan",
        description=None,
        sort_order=10,
        is_active=is_active,
    )
    db.add(plan)
    db.commit()
    return plan


def seed_offer(
    db: Session,
    plan: ProductPlan,
    *,
    slug: str,
    offer_type: str = "rental",
    is_active: bool = True,
) -> ProductOffer:
    offer = ProductOffer(
        plan_id=plan.id,
        slug=slug,
        name=slug,
        offer_type=offer_type,
        duration_days=30 if offer_type == "rental" else None,
        is_active=is_active,
    )
    db.add(offer)
    db.commit()
    return offer


def seed_capability(
    db: Session,
    plan: ProductPlan,
    *,
    key: str,
    is_customer_facing: bool = True,
    is_active: bool = True,
    enabled: bool = True,
) -> Capability:
    capability = Capability(
        key=key,
        name=key,
        category="general",
        description=None,
        availability="available",
        is_customer_facing=is_customer_facing,
        is_active=is_active,
    )
    db.add(capability)
    db.commit()
    db.add(
        PlanCapability(
            plan_id=plan.id,
            capability_id=capability.id,
            enabled=enabled,
        )
    )
    db.commit()
    return capability


def test_public_product_list_returns_active_products_in_order() -> None:
    with make_session() as db:
        seed_payment_bot_catalog(db)
        first = seed_product(db, slug="aaa-first", name="AAA First")
        seed_product(db, slug="zzz-hidden", name="Hidden", is_active=False)

        client = make_client(db)

        try:
            response = client.get("/api/v1/catalog/products")

            assert response.status_code == 200

            body = response.json()

            assert body["success"] is True

            products = body["data"]["products"]

            assert [item["slug"] for item in products] == [
                "payment-bot",
                "aaa-first",
            ]

            assert products[0] == {
                "slug": "payment-bot",
                "name": products[0]["name"],
                "description": products[0]["description"],
            }

            assert set(products[0].keys()) == {
                "slug",
                "name",
                "description",
            }
        finally:
            app.dependency_overrides.clear()


def test_public_product_list_excludes_inactive_products() -> None:
    with make_session() as db:
        seed_product(db, slug="gone", name="Gone", is_active=False)

        client = make_client(db)

        try:
            response = client.get("/api/v1/catalog/products")

            assert response.status_code == 200
            assert response.json()["data"]["products"] == []
        finally:
            app.dependency_overrides.clear()


def test_public_product_list_requires_no_auth() -> None:
    with make_session() as db:
        seed_payment_bot_catalog(db)

        client = make_client(db)

        try:
            # No Authorization header and no session cookie on purpose.
            response = client.get("/api/v1/catalog/products")

            assert response.status_code == 200
        finally:
            app.dependency_overrides.clear()


def test_public_product_detail_still_works() -> None:
    with make_session() as db:
        seed_payment_bot_catalog(db)

        client = make_client(db)

        try:
            response = client.get("/api/v1/catalog/products/payment-bot")

            assert response.status_code == 200
            assert response.json()["data"]["slug"] == "payment-bot"
        finally:
            app.dependency_overrides.clear()


def test_public_product_detail_excludes_inactive_nested_records() -> None:
    with make_session() as db:
        product = seed_product(db, slug="nested", name="Nested")
        active_plan = seed_plan(db, product, code="ACTIVE")
        inactive_plan = seed_plan(db, product, code="OLD", is_active=False)
        seed_offer(db, active_plan, slug="nested-active-rental")
        seed_offer(
            db, active_plan, slug="nested-old-rental", is_active=False
        )
        seed_offer(db, inactive_plan, slug="nested-plan-gone")
        seed_capability(db, active_plan, key="nested-cap-public")
        seed_capability(
            db, active_plan, key="nested-cap-internal", is_customer_facing=False
        )
        seed_capability(
            db, active_plan, key="nested-cap-retired", is_active=False
        )
        seed_capability(
            db, active_plan, key="nested-cap-disabled", enabled=False
        )
        seed_capability(db, inactive_plan, key="nested-cap-other-plan")

        client = make_client(db)

        try:
            response = client.get("/api/v1/catalog/products/nested")

            assert response.status_code == 200

            plans = response.json()["data"]["plans"]

            assert [plan["code"] for plan in plans] == ["ACTIVE"]
            assert [offer["slug"] for offer in plans[0]["offers"]] == [
                "nested-active-rental"
            ]
            assert [cap["key"] for cap in plans[0]["capabilities"]] == [
                "nested-cap-public"
            ]
        finally:
            app.dependency_overrides.clear()


def test_public_product_detail_returns_404_for_inactive_product() -> None:
    with make_session() as db:
        seed_product(db, slug="gone", name="Gone", is_active=False)

        client = make_client(db)

        try:
            response = client.get("/api/v1/catalog/products/gone")

            assert response.status_code == 404
        finally:
            app.dependency_overrides.clear()


def test_public_product_detail_returns_404_for_unknown_slug() -> None:
    with make_session() as db:
        client = make_client(db)

        try:
            response = client.get("/api/v1/catalog/products/not-found")

            assert response.status_code == 404
        finally:
            app.dependency_overrides.clear()
