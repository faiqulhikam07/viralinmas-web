# Current Task

**Status:** LOCAL VERIFIED — WEB — Customer-owned Orders & Payments Read API V1
**Updated:** 2026-09-21

## Latest stable checkpoint

- Branch (local): `feat/customer-commerce-read-v1`.
- Base: `main @ 3de35ce` (`feat(web): add telegram customer login flow`).

## Active task: WEB — Customer-owned Orders & Payments Read API V1

- Scope: customer-authenticated READ-ONLY commerce APIs untuk order/payment milik
  sendiri.
- Ownership eksplisit: `CustomerSession -> Customer.id -> CommerceOrder.customer_id`;
  payment ownership via `CommercePayment.order_id -> CommerceOrder.customer_id`.
- Routes: `GET /api/v1/customer/orders`,
  `GET /api/v1/customer/orders/{order_reference}`,
  `GET /api/v1/customer/payments`,
  `GET /api/v1/customer/payments/{payment_reference}`.
- Semua memakai `get_current_customer`; tanpa `customer_id` selector; unknown
  `customer_id` query diabaikan framework dan output tetap owned.
- Cross-customer detail = 404 (bukan 403).
- Customer-specific read schemas tanpa `id`, `request_id`,
  `provider_payment_id`, atau `order_id` internal.
- No checkout, no mutation, no gateway, no webhook, no purchase/download,
  no subscription/rental, no source sale, no frontend portal, no live Telegram.
- Customer Portal remains PLANNING.

## DONE

- Telegram Customer Login Request V1 = DONE at main @ 3de35ce.
- Customer Session & Ownership Foundation V1 = DONE at main @ c341fa8.
- Customer Portal Readiness Audit = DONE at main @ 1a9f5e0.
- Bot Registry Hardening V1 = DONE at main @ 53ef717.
- Bot Registry Readiness Audit = DONE.
- Payment Web control plane broadly DONE.

## VALIDATION

- Focused customer commerce read: 15 passed.
- Focused + related customer/auth/session/commerce: 93 passed.
- Full backend: 1423 passed / 18 skipped.
- Compile: PASS.
- `git diff --check`: PASS.
- Migration: NONE (no PostgreSQL-specific SQL; ordinary joins/equality only).
- Disposable PostgreSQL proof: N/A (no migration, no PG-specific behavior).
- `alembic check`: NOT RUN against live DB (local PG auth unavailable; no
  migration to verify).
- Frontend: NONE.
- Production/live Telegram: NOT RUN.

## NEXT

- Frontend customer portal login UI (diikuti approval batch terpisah).
- Checkout/gateway/purchase/subscription tetap BLOCKED sampai readiness gates approved.
- Telegram live bot adapter tetap OUT OF SCOPE sampai batch terpisah.
