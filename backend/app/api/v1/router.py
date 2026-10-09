from fastapi import APIRouter

from app.api.v1.admins import (
    router as admins_router,
)
from app.api.v1.audit_logs import (
    router as audit_logs_router,
)
from app.api.v1.auth import (
    router as auth_router,
)
from app.api.v1.bots import (
    router as bots_router,
)
from app.api.v1.dashboard import (
    router as dashboard_router,
)
from app.api.v1.health import (
    router as health_router,
)
from app.api.v1.payment import (
    router as payment_router,
)
from app.api.v1.payment_memberships import (
    router as payment_memberships_router,
)
from app.api.v1.payment_membership_write import (
    router as payment_membership_write_router,
)
from app.api.v1.payment_packages_write import (
    router as payment_packages_write_router,
)
from app.api.v1.payment_personal_links import (
    router as payment_personal_links_router,
)
from app.api.v1.payment_promos import (
    router as payment_promos_router,
)
from app.api.v1.payment_manual_operations import (
    router as payment_manual_operations_router,
)
from app.api.v1.payment_settings import (
    router as payment_settings_router,
)
from app.api.v1.payment_channels import (
    router as payment_channels_router,
)
from app.api.v1.broadcast_templates import (
    router as broadcast_templates_router,
)
from app.api.v1.broadcast_jobs import (
    router as broadcast_jobs_router,
)
from app.api.v1.payment_support import (
    router as payment_support_router,
)
from app.api.v1.payment_vs_config import (
    router as payment_vs_config_router,
)
from app.api.v1.payment_talents import (
    router as payment_talents_router,
)
from app.api.v1.payment_transaction_decisions import (
    router as payment_transaction_decisions_router,
)
from app.api.v1.bot_blocklist import (
    router as bot_blocklist_router,
)
from app.api.v1.telegram_actions import (
    router as telegram_actions_router,
)
from app.api.v1.telegram_health import (
    router as telegram_health_router,
)
from app.api.v1.payment_rejoin import (
    router as payment_rejoin_router,
)
from app.api.v1.catalog_manage import (
    router as catalog_manage_router,
)
from app.api.v1.product_catalog import (
    router as product_catalog_router,
)
from app.api.v1.analytics import (
    router as analytics_router,
)
from app.api.v1.bot_instances import (
    router as bot_instances_router,
)
from app.api.v1.customers import (
    router as customers_router,
)
from app.api.v1.customer import (
    router as customer_router,
)
from app.api.v1.customer_auth_internal import (
    router as customer_auth_internal_router,
)
from app.api.v1.commerce_orders import (
    router as commerce_orders_router,
)
from app.api.v1.commerce_payments import (
    router as commerce_payments_router,
)
from app.api.v1.commerce_manual_payments import router as commerce_manual_payments_router
from app.api.v1.commerce_global_payment_settings import router as commerce_global_payment_settings_router
from app.api.v1.commerce_webhooks import (
    router as commerce_webhooks_router,
)
from app.api.v1.public_checkout import (
    router as public_checkout_router,
)
from app.api.v1.operations import (
    router as operations_router,
)
from app.api.v1.backups import (
    router as backups_router,
)
from app.api.v1.bot_definition import (
    router as bot_definition_router,
)

api_router = APIRouter()


api_router.include_router(
    health_router
)

api_router.include_router(
    auth_router
)

api_router.include_router(
    bots_router
)

api_router.include_router(
    dashboard_router
)

api_router.include_router(
    audit_logs_router
)

api_router.include_router(
    admins_router
)

api_router.include_router(
    payment_router
)

api_router.include_router(
    payment_settings_router
)

api_router.include_router(
    payment_channels_router
)

api_router.include_router(
    broadcast_templates_router
)

api_router.include_router(
    broadcast_jobs_router
)

api_router.include_router(
    payment_support_router
)

api_router.include_router(
    payment_vs_config_router
)

api_router.include_router(
    payment_talents_router
)

api_router.include_router(
    payment_transaction_decisions_router
)

api_router.include_router(
    payment_packages_write_router
)

api_router.include_router(
    payment_personal_links_router
)

api_router.include_router(
    payment_promos_router
)

api_router.include_router(
    payment_manual_operations_router
)

api_router.include_router(
    payment_memberships_router
)

api_router.include_router(
    payment_membership_write_router
)

api_router.include_router(
    bot_blocklist_router
)

api_router.include_router(
    telegram_actions_router
)

api_router.include_router(
    telegram_health_router
)

api_router.include_router(
    payment_rejoin_router
)

api_router.include_router(
    product_catalog_router
)

api_router.include_router(
    catalog_manage_router
)

api_router.include_router(
    analytics_router
)

api_router.include_router(
    customers_router
)

api_router.include_router(
    customer_router
)

api_router.include_router(
    customer_auth_internal_router
)

api_router.include_router(
    commerce_orders_router
)

api_router.include_router(
    commerce_payments_router
)

api_router.include_router(commerce_manual_payments_router)
api_router.include_router(commerce_global_payment_settings_router)

api_router.include_router(
    commerce_webhooks_router
)

api_router.include_router(
    public_checkout_router
)

api_router.include_router(
    operations_router
)

api_router.include_router(
    backups_router
)

api_router.include_router(
    bot_definition_router
)

api_router.include_router(
    bot_instances_router
)