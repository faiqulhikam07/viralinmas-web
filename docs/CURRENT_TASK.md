# Current Task

**Status:** LOCAL CODED / AUTOMATED TESTED — COM-008 DOKU Sandbox Adapter V1
**Updated:** 2026-09-23

## Active task: PUB-005 — Public Pricing + Sales Policy

- Implemented data-driven pricing for Payment Bot on `/products/payment-bot`.
- Pricing sourced from catalog/domain data (backend `ProductOffer.price`, seed in `product_catalog_service.py`).
- All 6 prices verified correct:
  - Basic Rental 30 hari: Rp20.000
  - Basic Source Code: Rp200.000
  - Pro Rental 30 hari: Rp50.000
  - Pro Source Code: Rp500.000
  - Ultimate Rental 30 hari: Rp75.000
  - Ultimate Source Code: Rp990.000
- IDR format consistent using `Intl.NumberFormat("id-ID", { style: "currency", currency: "IDR" })`.
- Basic/Pro/Ultimate plans clearly displayed with rental vs source options.
- Added policy/terms section (Rental Policy & Source Code Policy) to product detail page.
- Added FAQ section with 6 cards including pricing-related questions.
- No checkout/payment flow created.
- No DOKU/KlikQRIS adapter touched.
- No Payment Bot repo touched.
- No private/admin flow changed.
- Public-storefront mode remains safe.

## Validation (PUB-005 — Public Pricing + Sales Policy, fix batch)

- Support wording audit: PASS. Only owner-approved wording used ("support teknis
  tersedia selama masa rental", "laporan kendala dapat dikirim 24/7",
  "penanganan mengikuti prioritas dan tingkat kendala"). No 24/7 human response
  implication anywhere in frontend/backend/catalog/docs.
- `test_public_offer_presentation.py` updated: renamed
  `test_no_invented_pricing_or_checkout` to
  `test_no_unauthorized_checkout_or_mutation_paths` — now allows owner-authorized
  pricing but still blocks checkout/commerce/mutation paths.
- Backend focused catalog tests: 28 passed (public catalog API 11 + manage 14 +
  product catalog 2 + presentation 5 — after fix).
- Full backend suite: 1473 passed, 19 skipped, 0 collection errors
  (test bootstrap fix: `backend/tests/conftest.py` sets
  `APP_ENV=test` + `DATABASE_URL=sqlite+pysqlite:///:memory:` via
  `setdefault` before `app.core.config` import; previously 3 collection
  errors in `test_analytics_retention_timezone`, `test_backup_api`,
  `test_backup_service` when `DATABASE_URL` unset).
- `compileall`: PASS.
- Migration `f7a8b9c0d1e2` (add price to product_offers): chain from
  `f5b7d9e1c3a8` (existing HEAD). Non-destructive: nullable Integer add_column
  only. Downgrade: drop_column. Multiple heads (8) pre-existing, not introduced
  by this batch.
- Price contract: all 6 prices verified via automated test (seed + API roundtrip).
  No hardcoded prices in React components; price sourced from
  `ProductOffer.price` catalog/domain data.
- DOKU/KlikQRIS: untouched (verified via `git diff --stat`).
- Public product catalog API: PASS. Commerce order/payment existing contracts: PASS.
- Frontend lint: PASS. `tsc --noEmit`: PASS. Production build: PASS (41 pages).
- `git diff --check`: PASS.
- Files modified: 13 (all PUB-005 related, no unrelated changes) + 1 untracked
  (migration). Payment flow unchanged. Payment Bot repo untouched. Git mutation: NONE.

## Previous task: COM-008 DOKU Sandbox Adapter V1

- Baseline: `main @ c9b288e` (`feat(deploy): prepare public commerce split hosting`).
- Jalur yang dipilih: **DOKU Checkout non-SNAP**. Kontrak resmi saat ini
  menyediakan backend create `POST /checkout/v1/payment`, pembatasan metode
  pembayaran ke `QRIS`, signed status query
  `GET /orders/v1/status/{order.invoice_number}`, serta kredensial
  `Client-Id` + Secret Key yang sesuai dengan boundary WEB saat ini.
- Direct API/SNAP QRIS tidak dipilih untuk V1 karena membutuhkan kontrak H2H
  tambahan (`Authorization` B2B token, `X-PARTNER-ID`, `X-EXTERNAL-ID`,
  `CHANNEL-ID`, merchant/terminal identity) yang tidak boleh diasumsikan hanya
  dari status akun merchant terverifikasi.
- Adapter baru `DOKU_CHECKOUT_SANDBOX` berada di belakang
  `PaymentProviderRequest`/`ProviderPaymentResult`; KlikQRIS tetap utuh sebagai
  adapter sandbox yang sudah ada. Midtrans account recovery tetap urusan
  eksternal/pending dan bukan dependency batch ini.
- Sandbox fail-closed: hanya `https://api-sandbox.doku.com`, mode sandbox wajib,
  credential dari environment dengan `SecretStr`, timeout 1..30 detik, body
  JSON yang ditandatangani identik dengan bytes yang dikirim, dan error tidak
  memuat response body/credential.
- Create memakai invoice/amount/currency/idempotency server-side, hanya membuka
  QRIS Checkout, dan selalu kembali sebagai canonical `PENDING`. Status
  `SUCCESS` hanya menjadi `PAID` setelah signed status query mengembalikan
  invoice dan nominal yang cocok; unknown/malformed/mismatch fail closed.
- Credential DOKU sandbox tersedia di environment (`DOKU_SANDBOX_ENABLED=true`, `DOKU_SANDBOX_MODE=true`, `DOKU_SANDBOX_BASE_URL=https://api-sandbox.doku.com`, `DOKU_CLIENT_ID` + `DOKU_SECRET_KEY` tersedia). Real sandbox lifecycle **SUDAH DIBUKTIKAN**: create HTTP 200 → provider PENDING, status query → PENDING, canonical status PENDING, reference valid, amount valid, payment URL returned (`https://staging.doku.com/checkout-link-v2/...`). Simulator (`https://sandbox.doku.com/integration/simulator/`) **tidak dapat diautomasi** (browser-based only). SUCCESS → PAID **belum dibuktikan live**; mapping covered oleh mocked tests.
- **Real contract fixes**: `payment_method_types=["QRIS"]` dipaksakan menyebabkan "PAYMENT CHANNEL IS INACTIVE" — per [DOKU official docs](https://developers.doku.com/accept-payments/doku-checkout/integration-guide/backend-integration.md), `payment_method_types` **optional** → dibuat optional di adapter. Real DOKU sandbox checkout URL menggunakan `staging.doku.com` bukan `sandbox.doku.com` → host allowlist diperluas ke `{"sandbox.doku.com", "staging.doku.com"}`. Regression test ditambahkan.
- COM-008 **PROSES** (tetap; real DOKU sandbox create + status PENDING proven, SUCCESS→PAID belum live)
- COM-009 **PLANNING** (tetap)

## Validation (COM-008 DOKU)

- Focused DOKU adapter: `20 passed` (18 original + 2 real-contract regression).
- Focused combined (DOKU 20 + KlikQRIS 11 + gateway compatibility 7 +
  CommercePayment API 16): `59 passed`.
- Full backend: `1471 passed, 19 skipped`.
- `compileall`: PASS. `git diff --check`: PASS.
- Schema/migration tidak berubah; Alembic tidak diperlukan.
- Real sandbox create + status PENDING proven via live DOKU API.
- Real-contract adapter fixes: `payment_method_types` optional, `staging.doku.com` host allowlist.
- Real money: NO. Production: NO. Payment Bot: untouched. Git mutation: NONE.

## Previous task: Public Commerce Deployment Split Readiness

- Baseline saat pengerjaan: `main @ cb5f019`
  (`fix(commerce): align KlikQRIS adapter with sandbox contract`).
- Target: `viralinmas.biz.id` → Netlify public storefront;
  `api.viralinmas.biz.id` → VPS Nginx HTTPS → FastAPI `127.0.0.1:8000`.
- Public-storefront mode keeps public catalog/docs/demo routes and blocks
  `/admin`, `/login`, dan `/app`; local/full mode remains unchanged.
- Netlify monorepo config, API-only Nginx TLS/bootstrap templates, fail-closed
  backend env-name template, and split deployment runbook are prepared only.
- CORS/CSRF remain exact-origin; no wildcard or mutation bypass.
- Admin/customer cross-subdomain auth is deliberately not enabled in this
  public deployment mode; cookie Domain is not broadened.
- All Telegram execution gates and commerce real-payment execution remain
  disabled. KlikQRIS sandbox credential is not promoted.
- `router.viralinmas.biz.id`, Payment Bot, VPS, DNS, Netlify, production DB,
  and live Telegram were not touched.
- Midtrans readiness is blocked by owner pricing. Public privacy/terms/legal
  also remain owner work; no price or legal term was invented.

## Validation (public commerce split)

- Deployment/CORS/public-catalog focused tests: `23 passed`.
- Frontend lint: PASS.
- Frontend `tsc --noEmit`: PASS.
- Production build with `NEXT_PUBLIC_DEPLOYMENT_MODE=public-storefront`: PASS
  (`41` pages); repeated in an isolated copy after an owner `next dev` process
  appeared in the primary checkout.
- Browser QA with synthetic catalog API: PASS for `/`, `/products`,
  `/products/payment-bot`, `/faq`, `/docs`, and `/demo` on desktop/mobile;
  no horizontal overflow, admin links, or new console warnings/errors.
- Private route QA: `/admin`, `/admin/orders`, `/login`, `/app`, `/app/orders`,
  and legacy `/payment/transactions` all resolved to `/` without private UI.
- Full backend and compileall: NOT RUN / NOT REQUIRED (backend application
  source unchanged; only one static deployment-contract test added).
- `git diff --check`: PASS.

## Previous task: KlikQRIS Real Sandbox Lifecycle Gate (COM-008)

- Scope: prove the real KlikQRIS sandbox lifecycle with the existing
  adapter; WEB domain only; payment-bot untouched; COM-009 webhook stays
  separate (no public webhook/fulfillment here).
- Official sandbox contract used (no invented endpoint/field): base
  `https://klikqris.com/api/sandbox`, `POST /qris/create`,
  `GET /qris/status/{order_id}`, auth `x-api-key` + `id_merchant`.
- Sandbox config verified active without printing secrets
  (enabled/provider/base-url presence + merchant presence only).
- Real lifecycle evidence this batch: unique sandbox create → provider
  PENDING → status PENDING; order/reference valid; payable total
  consistent between create and status. No real money, no production.
- Simulator: no automatable official simulator found (guessed
  `/qris/simulate*`, `/sandbox/simulate`, `/qris/pay`, `/qris/callback`
  all 404/HTML; public docs/login pages expose no simulator control),
  so SUCCESS→PAID was NOT proven live; SUCCESS→PAID mapping itself is
  covered by mocked adapter tests only. Owner manual test not requested.
- Adapter source fixes required by the real contract (with regression
  tests): create payload is order_id + amount only (extra fields → HTTP
  422); response envelope unwrapped from `data` (top-level `status` is a
  boolean, not payment status); decimal money strings parsed as IDR
  rupiah with non-zero sen rejected; `qris_url`/`qris_image` accepted as
  QR payload; spike settings test isolated from local `.env`.
- COM-008 stays PROSES (real SUCCESS not proven); COM-009 stays PLANNING.

## Previous task: Payment Provider Access & Sandbox Spike (COM-008 spike)

- Scope: provider-neutral gateway compatibility spike on top of the
  existing COM-007 `CommercePayment` + Protocol/DTO/registry/service.
- Payment Bot untouched; no live provider call; no credential/secret read.
- GoPay / GoPay Merchant: ACCESS NOT VERIFIED (no validated contract/API
  in repo; compatibility mapping only, no invented endpoints).
- Design: neutral mapping in
  `backend/app/services/commerce_payment_gateway.py`, separate from the
  domain service; webhook decision fail-closed; PAID stays unforgable
  from frontend/admin; amount/order identity server-side only.
- Config: `COMMERCE_PAYMENT_GATEWAY_*` names added to
  `backend/.env.example` + `Settings` (disabled/empty by default).

## Previous task: Customer Login Frontend Flow V1 (AUTH-011)

- Scope: Add the customer `/app` Telegram passwordless login flow on top of
  the existing request/status/exchange API.
- Request an opaque challenge, build a deep-link only from the public
  `NEXT_PUBLIC_CUSTOMER_LOGIN_BOT_USERNAME`, poll status with bounded retries,
  exchange a verified challenge once, and enter the customer session.
- Retry and cleanup paths are explicit; admin `/login`, Payment Bot, and live
  Telegram are unchanged.

## Existing AUTH-011 runtime foundation

- Scope: Implement runtime Telegram khusus customer login sebagai process terpisah dari Web API dan Payment Bot (`scripts/run_customer_login_bot.py` + `app/services/customer_telegram_login_bot_service.py`).
- Long-poll Telegram getUpdates separately from FastAPI Web.
- Handle private `/start <challenge>`.
- Telegram `from.id` = authoritative user ID; username optional snapshot.
- Stable `event_id` from Telegram `update_id`.
- Send signed proof to `POST /api/v1/internal/customer-auth/telegram/proofs` with exact HMAC parity with Web verifier.
- Config/env settings for bot token, web URL, bot key, key_id, proof secret; missing/unsafe config fails closed.
- Bounded retry for network/5xx; duplicate updates safe/idempotent.
- No direct Web database access, no CustomerSession creation, no Payment Bot used as auth runtime, no secrets/tokens/raw challenges/sensitive bodies in logs.
- Optional simple Telegram confirmation after proof received (failure of sendMessage does not cancel received proof).

## Validation

- Focused login bot tests: 5 passed.
- Focused proof API & login tests: 36 passed.
- Compileall: PASS.
- `git diff --check`: PASS.
- Live Telegram: NO.
- Secrets read: NO.
- Git mutation: NONE.
- Frontend flow implementation: local/static validation pending final browser
  and live Telegram enablement gates.

## Validation (COM-008 lifecycle gate)

- Focused: 70 passed (`test_doku_checkout_sandbox_adapter.py` 20 incl. real-contract regression + `test_klikqris_sandbox_adapter.py` 11 incl. real-contract envelope/payload/money regression + `test_commerce_payment_gateway_spike.py` 7 + `test_commerce_payment_api.py` 16 + order/customer-commerce 28).
- Full backend: 1471 passed / 19 skipped.
- Real sandbox: DOKU create HTTP 200 → PENDING + status PENDING proven via adapter with live transport; order/reference valid; payable total consistent; payment URL returned (`staging.doku.com`). KlikQRIS real sandbox lifecycle proven earlier.
- Simulator: DOKU `https://sandbox.doku.com/integration/simulator/` exists but browser-based (not automatable); KlikQRIS no automatable simulator. SUCCESS→PAID NOT proven live; mapping covered by mocked adapter tests only. Owner manual test not requested.
- Secret values never printed/stored; probe/lifecycle scripts removed.
- `compileall`: PASS. `git diff --check`: PASS. No schema change, so no alembic requirement.
- Live Telegram: NO. Real payment: NO. Production: NO. Payment Bot: untouched.

- COM-008: PROSES (tetap; real DOKU sandbox create + status PENDING proven, SUCCESS→PAID belum live)
- COM-009: PLANNING (tetap)
- AUTH-011: PROSES (tetap)
- PUB-005: DONE — Public Pricing + Sales Policy implemented and validated
- Area 10: PROSES

## DECISIONS

Dedicated Platform/Login Bot decision is locked in `docs/project/DECISIONS.md`; Payment Bot remains excluded from customer auth.

## Active task: LEGAL-001 — Public Legal & Business Policies

- Scope: Create public policy pages for the VIRALINMAS Digital storefront.
- Routes added: `/privacy`, `/terms`, `/refund-policy`, `/contact`.
- Owner-approved content used for all policy text. No invented legal terms, contact data, or identity information.
- Contact page shows only VIRALINMAS Digital, business description, and website https://viralinmas.biz.id. No hardcoded Telegram/WhatsApp/email contact values.
- Static revision date used: 23 September 2026.
- All legal pages converted to server components (no "use client") since no browser state or event handlers are needed.
- Footer updated with links: Privacy, Terms, Refund Policy, Contact.
- Public-storefront mode preserves all legal routes; /admin, /login, /app remain blocked.

### Validation

- Frontend lint: PASS
- `tsc --noEmit`: PASS
- Production build with `NEXT_PUBLIC_DEPLOYMENT_MODE=public-storefront`: PASS
- Browser QA desktop + mobile on /privacy, /terms, /refund-policy, /contact: PASS
- Private route regression (/admin, /login, /app remain blocked): PASS
- Footer links work: PASS
- `git diff --check`: PASS
- Payment flow changed: NO
- DOKU/KlikQRIS touched: NO
- Payment-Bot touched: NO
- Secrets read: NO
- Git mutation: NONE
