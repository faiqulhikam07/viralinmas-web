from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Capability,
    CapabilityAvailability,
    PlanCapability,
    Product,
    ProductOffer,
    ProductOfferType,
    ProductPlan,
)


@dataclass(frozen=True)
class CapabilitySeed:
    key: str
    name: str
    category: str
    availability: CapabilityAvailability = CapabilityAvailability.AVAILABLE
    is_customer_facing: bool = True


CAPABILITIES: tuple[CapabilitySeed, ...] = (
    CapabilitySeed("package_management", "Package Management", "commerce"),
    CapabilitySeed("package_visibility", "Package Visibility", "commerce"),
    CapabilitySeed("checkout", "Automated Checkout", "commerce"),
    CapabilitySeed("payment_qris", "QRIS Payment", "commerce"),
    CapabilitySeed("payment_dana", "DANA Payment", "commerce"),
    CapabilitySeed("transaction_management", "Transaction Management", "commerce"),
    CapabilitySeed("multi_package_purchase", "Multi-package Purchase", "commerce"),
    CapabilitySeed("membership_access", "Membership Access", "access"),
    CapabilitySeed("personal_invite_link", "Personal Invite Link", "access"),
    CapabilitySeed("join_request_access", "Join Request Access", "access"),
    CapabilitySeed("user_management_basic", "Basic Member Management", "customer"),
    CapabilitySeed("branding_basic", "Basic Branding", "customization"),
    CapabilitySeed("reporting_basic", "Basic Reporting", "reporting"),
    CapabilitySeed("membership_revoke", "Revoke Membership", "membership"),
    CapabilitySeed("membership_restore", "Restore Membership", "membership"),
    CapabilitySeed("membership_rejoin", "Rejoin Workflow", "membership"),
    CapabilitySeed("access_resend", "Resend Access", "membership"),
    CapabilitySeed("bot_blocklist", "Bot Blocklist", "membership"),
    CapabilitySeed("manual_sale", "Manual Sale", "sales"),
    CapabilitySeed("manual_claim", "Manual Claim", "sales"),
    CapabilitySeed("promo_management", "Promo Management", "promotion"),
    CapabilitySeed("promo_fixed_discount", "Fixed Discount", "promotion"),
    CapabilitySeed("promo_percentage_discount", "Percentage Discount", "promotion"),
    CapabilitySeed("promo_quota", "Promo Quota", "promotion"),
    CapabilitySeed("broadcast", "Broadcast", "marketing"),
    CapabilitySeed("broadcast_templates", "Broadcast Templates", "marketing"),
    CapabilitySeed("broadcast_targeting", "Broadcast Targeting", "marketing"),
    CapabilitySeed("package_custom_banner", "Package Custom Banner", "customization"),
    CapabilitySeed("package_custom_caption", "Package Custom Caption", "customization"),
    CapabilitySeed("support_inbox", "Support Inbox", "support"),
    CapabilitySeed("reporting_standard", "Standard Reporting", "reporting"),
    CapabilitySeed("data_export", "Data Export", "reporting"),
    CapabilitySeed("additional_admins", "Additional Bot Admins", "team"),
    CapabilitySeed("connected_channels", "Connected Channels", "telegram_assets"),
    CapabilitySeed("channel_health", "Channel Health", "telegram_assets"),
    CapabilitySeed("channel_member_stats", "Channel Member Statistics", "telegram_assets"),
    CapabilitySeed("testimonial_automation", "Testimonial Automation", "automation"),
    CapabilitySeed(
        "reporting_advanced",
        "Advanced Reporting",
        "reporting",
        availability=CapabilityAvailability.PLANNED,
    ),
    CapabilitySeed(
        "advanced_segmentation",
        "Advanced Segmentation",
        "marketing",
        availability=CapabilityAvailability.PLANNED,
    ),
    CapabilitySeed(
        "campaign_analytics",
        "Campaign Analytics",
        "marketing",
        availability=CapabilityAvailability.PLANNED,
    ),
    CapabilitySeed(
        "scheduled_broadcast",
        "Scheduled Broadcast",
        "marketing",
        availability=CapabilityAvailability.PLANNED,
    ),
    CapabilitySeed(
        "advanced_rbac",
        "Advanced Team Permissions",
        "team",
        availability=CapabilityAvailability.PLANNED,
    ),
)

BASIC_CAPABILITIES = {
    "package_management",
    "package_visibility",
    "checkout",
    "payment_qris",
    "payment_dana",
    "transaction_management",
    "multi_package_purchase",
    "membership_access",
    "personal_invite_link",
    "join_request_access",
    "user_management_basic",
    "branding_basic",
    "reporting_basic",
}

PRO_CAPABILITIES = BASIC_CAPABILITIES | {
    "membership_revoke",
    "membership_restore",
    "membership_rejoin",
    "access_resend",
    "bot_blocklist",
    "manual_sale",
    "manual_claim",
    "promo_management",
    "promo_fixed_discount",
    "promo_percentage_discount",
    "promo_quota",
    "broadcast",
    "broadcast_templates",
    "broadcast_targeting",
    "package_custom_banner",
    "package_custom_caption",
    "support_inbox",
    "reporting_standard",
    "data_export",
    "additional_admins",
}

ULTIMATE_CAPABILITIES = PRO_CAPABILITIES | {
    "connected_channels",
    "channel_health",
    "channel_member_stats",
    "testimonial_automation",
}

PLAN_CAPABILITIES = {
    "BASIC": BASIC_CAPABILITIES,
    "PRO": PRO_CAPABILITIES,
    "ULTIMATE": ULTIMATE_CAPABILITIES,
}


def _get_or_create_product(db: Session) -> Product:
    product = db.scalar(select(Product).where(Product.slug == "payment-bot"))
    if product is None:
        product = Product(
            slug="payment-bot",
            name="Payment Bot",
            description="Telegram membership payment and access automation.",
        )
        db.add(product)
        db.flush()
    return product


def _get_or_create_plan(
    db: Session,
    *,
    product: Product,
    code: str,
    slug: str,
    name: str,
    description: str,
    sort_order: int,
) -> ProductPlan:
    plan = db.scalar(
        select(ProductPlan).where(
            ProductPlan.product_id == product.id,
            ProductPlan.code == code,
        )
    )
    if plan is None:
        plan = ProductPlan(
            product_id=product.id,
            code=code,
            slug=slug,
            name=name,
            description=description,
            sort_order=sort_order,
        )
        db.add(plan)
        db.flush()
    return plan


def seed_payment_bot_catalog(db: Session) -> None:
    """Seed the first VIRALINMAS product catalog without setting prices.

    Safe to run repeatedly. Planned capabilities are registered but intentionally
    not mapped to a plan until they are ready to ship.
    """
    product = _get_or_create_product(db)

    plans = {
        "BASIC": _get_or_create_plan(
            db,
            product=product,
            code="BASIC",
            slug="basic",
            name="Basic",
            description="Mulai menjual akses membership Telegram secara otomatis.",
            sort_order=10,
        ),
        "PRO": _get_or_create_plan(
            db,
            product=product,
            code="PRO",
            slug="pro",
            name="Pro",
            description="Otomatiskan pengelolaan bisnis membership.",
            sort_order=20,
        ),
        "ULTIMATE": _get_or_create_plan(
            db,
            product=product,
            code="ULTIMATE",
            slug="ultimate",
            name="Ultimate",
            description="Kelola operasi Telegram yang lebih kompleks.",
            sort_order=30,
        ),
    }

    capabilities: dict[str, Capability] = {}
    for item in CAPABILITIES:
        capability = db.scalar(select(Capability).where(Capability.key == item.key))
        if capability is None:
            capability = Capability(
                key=item.key,
                name=item.name,
                category=item.category,
                availability=item.availability,
                is_customer_facing=item.is_customer_facing,
            )
            db.add(capability)
            db.flush()
        capabilities[item.key] = capability

    for plan_code, capability_keys in PLAN_CAPABILITIES.items():
        plan = plans[plan_code]
        for capability_key in capability_keys:
            capability = capabilities[capability_key]
            mapping = db.scalar(
                select(PlanCapability).where(
                    PlanCapability.plan_id == plan.id,
                    PlanCapability.capability_id == capability.id,
                )
            )
            if mapping is None:
                db.add(
                    PlanCapability(
                        plan_id=plan.id,
                        capability_id=capability.id,
                        enabled=True,
                    )
                )

    offer_specs = (
        ("payment-bot-basic-rental", "Basic Rental", plans["BASIC"].id, ProductOfferType.RENTAL, 30, 20000),
        ("payment-bot-basic-source", "Basic Source", plans["BASIC"].id, ProductOfferType.SOURCE, None, 200000),
        ("payment-bot-pro-rental", "Pro Rental", plans["PRO"].id, ProductOfferType.RENTAL, 30, 50000),
        ("payment-bot-pro-source", "Pro Source", plans["PRO"].id, ProductOfferType.SOURCE, None, 500000),
        ("payment-bot-ultimate-rental", "Ultimate Rental", plans["ULTIMATE"].id, ProductOfferType.RENTAL, 30, 75000),
        ("payment-bot-ultimate-source", "Ultimate Source", plans["ULTIMATE"].id, ProductOfferType.SOURCE, None, 990000),
    )

    for slug, name, plan_id, offer_type, duration_days, price in offer_specs:
        offer = db.scalar(select(ProductOffer).where(ProductOffer.slug == slug))
        if offer is None:
            db.add(
                ProductOffer(
                    plan_id=plan_id,
                    slug=slug,
                    name=name,
                    offer_type=offer_type,
                    duration_days=duration_days,
                    price=price,
                )
            )
        else:
            offer.price = price

    db.commit()
