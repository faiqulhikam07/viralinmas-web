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


def test_public_payment_bot_catalog() -> None:
    with make_session() as db:
        seed_payment_bot_catalog(db)

        def override_get_db():
            yield db

        app.dependency_overrides[get_db] = override_get_db

        try:
            client = TestClient(app)

            response = client.get(
                "/api/v1/catalog/products/payment-bot"
            )

            assert response.status_code == 200

            body = response.json()

            assert body["success"] is True
            assert body["data"]["slug"] == "payment-bot"

            plans = body["data"]["plans"]

            assert [
                plan["code"]
                for plan in plans
            ] == [
                "BASIC",
                "PRO",
                "ULTIMATE",
            ]

            for plan in plans:
                assert len(plan["offers"]) == 2

                assert {
                    offer["offer_type"]
                    for offer in plan["offers"]
                } == {
                    "rental",
                    "source",
                }

                for offer in plan["offers"]:
                    assert "price" in offer
                    assert offer["price"] is not None
                    assert offer["price"] >= 0

                rental_offer = next(
                    (o for o in plan["offers"] if o["offer_type"] == "rental"), None
                )
                source_offer = next(
                    (o for o in plan["offers"] if o["offer_type"] == "source"), None
                )
                assert rental_offer is not None
                assert source_offer is not None
                assert rental_offer["price"] is not None
                assert source_offer["price"] is not None

            assert len(plans[0]["capabilities"]) < len(
                plans[1]["capabilities"]
            )

            assert len(plans[1]["capabilities"]) < len(
                plans[2]["capabilities"]
            )

            expected_prices = {
                "BASIC": {"rental": 20000, "source": 200000},
                "PRO": {"rental": 50000, "source": 500000},
                "ULTIMATE": {"rental": 75000, "source": 990000},
            }
            for plan in plans:
                for offer in plan["offers"]:
                    expected = expected_prices[plan["code"]][offer["offer_type"]]
                    assert offer["price"] == expected

        finally:
            app.dependency_overrides.clear()


def test_public_catalog_returns_404_for_unknown_product() -> None:
    with make_session() as db:

        def override_get_db():
            yield db

        app.dependency_overrides[get_db] = override_get_db

        try:
            client = TestClient(app)

            response = client.get(
                "/api/v1/catalog/products/not-found"
            )

            assert response.status_code == 404
            assert response.json()["detail"] == (
                "Product tidak ditemukan."
            )

        finally:
            app.dependency_overrides.clear()