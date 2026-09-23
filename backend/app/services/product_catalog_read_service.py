from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Capability,
    PlanCapability,
    Product,
    ProductOffer,
    ProductPlan,
)
from app.schemas.product_catalog import (
    PublicCapabilityData,
    PublicProductCatalogData,
    PublicProductOfferData,
    PublicProductPlanData,
    PublicProductSummary,
)


def list_public_products(db: Session) -> list[PublicProductSummary]:
    """List active public products in deterministic order (no auth required)."""
    products = db.scalars(
        select(Product)
        .where(Product.is_active.is_(True))
        .order_by(Product.id)
    ).all()

    return [
        PublicProductSummary(
            slug=product.slug,
            name=product.name,
            description=product.description,
        )
        for product in products
    ]


def get_public_product_catalog(
    db: Session,
    *,
    product_slug: str,
) -> PublicProductCatalogData | None:
    product = db.scalar(
        select(Product).where(
            Product.slug == product_slug,
            Product.is_active.is_(True),
        )
    )

    if product is None:
        return None

    plans = db.scalars(
        select(ProductPlan)
        .where(
            ProductPlan.product_id == product.id,
            ProductPlan.is_active.is_(True),
        )
        .order_by(ProductPlan.sort_order, ProductPlan.id)
    ).all()

    plan_data: list[PublicProductPlanData] = []

    for plan in plans:
        capabilities = db.scalars(
            select(Capability)
            .join(
                PlanCapability,
                PlanCapability.capability_id == Capability.id,
            )
            .where(
                PlanCapability.plan_id == plan.id,
                PlanCapability.enabled.is_(True),
                Capability.is_active.is_(True),
                Capability.is_customer_facing.is_(True),
            )
            .order_by(Capability.category, Capability.name)
        ).all()

        offers = db.scalars(
            select(ProductOffer)
            .where(
                ProductOffer.plan_id == plan.id,
                ProductOffer.is_active.is_(True),
            )
            .order_by(ProductOffer.id)
        ).all()

        public_product_offers: list[PublicProductOfferData] = []

        for offer in offers:
            public_product_offers.append(
                PublicProductOfferData(
                    slug=offer.slug,
                    name=offer.name,
                    offer_type=offer.offer_type,
                    duration_days=offer.duration_days,
                    price=offer.price,
                )
            )

        plan_data.append(
            PublicProductPlanData(
                code=plan.code,
                slug=plan.slug,
                name=plan.name,
                description=plan.description,
                capabilities=[
                    PublicCapabilityData(
                        key=capability.key,
                        name=capability.name,
                        category=capability.category,
                        availability=capability.availability,
                    )
                    for capability in capabilities
                ],
                offers=public_product_offers,
            )
        )

    return PublicProductCatalogData(
        slug=product.slug,
        name=product.name,
        description=product.description,
        plans=plan_data,
    )