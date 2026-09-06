from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.models import Capability, CapabilityAvailability, PlanCapability, Product, ProductOffer, ProductPlan
from app.services.product_catalog_service import seed_payment_bot_catalog


def make_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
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


def test_seed_payment_bot_catalog_is_idempotent() -> None:
    with make_session() as db:
        seed_payment_bot_catalog(db)
        seed_payment_bot_catalog(db)

        products = db.scalars(select(Product)).all()
        plans = db.scalars(select(ProductPlan).order_by(ProductPlan.sort_order)).all()
        offers = db.scalars(select(ProductOffer)).all()

        assert [(product.slug, product.name) for product in products] == [("payment-bot", "Payment Bot")]
        assert [plan.code for plan in plans] == ["STARTER", "PRO", "ULTIMATE"]
        assert len(offers) == 6


def test_plan_capabilities_are_incremental_and_planned_features_are_not_granted() -> None:
    with make_session() as db:
        seed_payment_bot_catalog(db)

        plans = {
            plan.code: plan
            for plan in db.scalars(select(ProductPlan)).all()
        }
        capability_by_id = {
            capability.id: capability
            for capability in db.scalars(select(Capability)).all()
        }

        def keys_for(plan_code: str) -> set[str]:
            rows = db.scalars(
                select(PlanCapability).where(
                    PlanCapability.plan_id == plans[plan_code].id,
                    PlanCapability.enabled.is_(True),
                )
            ).all()
            return {capability_by_id[row.capability_id].key for row in rows}

        starter = keys_for("STARTER")
        pro = keys_for("PRO")
        ultimate = keys_for("ULTIMATE")

        assert starter < pro < ultimate
        assert "personal_invite_link" in starter
        assert "promo_management" not in starter
        assert "promo_management" in pro
        assert "connected_channels" not in pro
        assert "connected_channels" in ultimate

        planned = db.scalars(
            select(Capability).where(
                Capability.availability == CapabilityAvailability.PLANNED
            )
        ).all()
        planned_keys = {capability.key for capability in planned}
        assert planned_keys
        assert planned_keys.isdisjoint(ultimate)
