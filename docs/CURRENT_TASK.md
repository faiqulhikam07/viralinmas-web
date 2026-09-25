# Current Task

**Status:** RENT-004 = PROSES — RENT-004A provisioning control-plane/job contract V1 (DONE — LOCAL)
**Updated:** 2026-09-25

## Active task: RENT-004A — Provisioning Architecture + Job Contract V1

- Baseline: `review/rent-003-wip @ 6ffdaab`; working tree clean at task start.
- New `BotProvisioningJob` control-plane contract only: ACTIVE entitlement →
  explicit OWNER request → immutable PENDING job snapshot → future trusted
  executor → future BotInstance/runtime evidence.
- Server derives customer/product/plan/offer from the canonical entitlement →
  purchase → order → item chain. Browser/admin may select an allowed release
  ID (or default to active current) but cannot override identity.
- DB enforces job ↔ entitlement/customer/product/plan/offer, job ↔
  definition/product, and job ↔ release/definition with portable composite
  UNIQUE/FK targets. Partial unique index allows only one non-terminal
  (`PENDING`/`RUNNING`) job per entitlement; repeat returns/reuses existing.
- States: `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`, `CANCELLED`. This batch
  creates `PENDING`, allows OWNER cancel only while `PENDING`, and exposes no
  manual RUNNING/SUCCEEDED path, no mark-success endpoint, no
  bot_instance_id injection, and no runtime execution.
- Enqueue never creates a `BotInstance`. RENT-003/COM-012 behavior unchanged.
- Owner APIs: enqueue/list/detail/cancel-PENDING. Admin: read only. Anonymous
  denied. Opaque `RNT-…`/`PRV-…` references externally.
- Minimal internal UI: `/admin/provisioning` + detail. Screens state that
  runtime provisioning is not executed there. No fake progress.
- Migration `a4f1c2d3e5b6` chains from RENT-003 `d9a4e6f1b2c3`; additive +
  reversible; single Alembic head preserved.
- Validation PASS: 17 focused SQLite provisioning tests + 57 regression
  (bot-definition/bot-instance/rental) + backend compileall + frontend
  ESLint/tsc. Two new PG provisioning constraint tests exist as explicit
  opt-in and were NOT executed; documented as pending.
- RENT-004 remains PROSES because only the control-plane/job contract exists.
  Explicit remaining: actual isolated runtime executor, RENT-005 secure token
  intake, runtime provider choice, real BotInstance/runtime creation, and
  production deployment.
- No Git mutation, deploy, production/VPS access, PM2/Docker execution,
  Telegram Bot API, Payment Bot/9Router mutation, secret access, or fake
  provisioning success.

## Previous task: RENT-003 — Version / Release Tracking + Upgrade Safety V1

- RENT-003 evidence correction: VERIFIED = implementation, SQLite 42 focused
  tests, code review, and presence of 2 newer PostgreSQL lifecycle-race
  tests. PENDING = execution of those 2 newest race tests and final PG
  migration roundtrip after the latest lifecycle-race fix. Earlier historical
  evidence is retained only for the state actually executed at that time.

- Baseline: `main @ 41c894b`; worktree clean at task start. Local migration
  head is now `d9a4e6f1b2c3`, directly after COM-012 head `c8f3d2a5e1b7`.
- `BotDefinitionRelease` now has database identity `UNIQUE (id,
  definition_id)`. `BotInstance (release_id, definition_id)` references that
  composite identity, so a release from another definition is rejected by
  SQLite and PostgreSQL even through a direct database write. `release_id`
  remains nullable for intentionally unassigned instances.
- Explicit `OWNER` selection can assign or switch to any active release from
  the same definition. `ADMIN` remains read-only. Same-target retry is
  idempotent; changing a definition's current release never moves instances.
- `bot_instance_release_history` is an append-only structured transition log.
  Composite foreign keys bind the instance and both from/to releases to the
  same definition; successful create-with-release or later switch appends one
  event, while same-target retry appends none. A normal `AuditLog` is also
  written for a real post-create release change.
- Instance reads expose selected release, definition current release, and
  honest control-plane state: `UNASSIGNED`, `CURRENT`, `NON_CURRENT`, or
  `INACTIVE_SELECTED`. No deployed/running/installed-version claim is made.
- Admin detail UI shows the read model and deterministic history. OWNER gets
  active same-definition choices with explicit confirmation; ADMIN can inspect
  but cannot mutate. The UI states that this performs no runtime deployment.
- Migration validates existing assignment rows before adding constraints and
  fails closed on mismatch. Fresh disposable PostgreSQL 18 upgrade/check,
  downgrade to `c8f3d2a5e1b7`, re-upgrade/check, direct composite-FK test, and
  two-session same-target locking/idempotency test passed.
- Validation PASS: 42 focused BotDefinition/BotInstance SQLite tests, 2
  PostgreSQL constraint/concurrency tests, backend compileall, frontend
  focused ESLint, and `tsc --noEmit`.
- RENT-004 isolated provisioning and RENT-005 secure token intake remain
  `PLANNING`. COM-012 entitlements do not create a BotInstance. No runtime,
  Telegram, filesystem, PM2, Docker, Payment Bot, or 9Router action was added.
- COM-008/COM-009 remain `PROSES`; no real SUCCESS→webhook→PAID proof was
  claimed. No deploy, production access/migration, secret access, or Git
  mutation occurred.

## Previous task: COM-012 — Rental / Subscription Entitlement V1

- Baseline: `main @ d378c8a`; worktree clean at task start.
- New orders now snapshot server-owned `ProductOffer.duration_days` into
  nullable `CommerceOrderItem.duration_days`. RENTAL uses the existing catalog
  validity bound of 1..3650 days;
  SOURCE requires `NULL`; browser-supplied duration cannot control the value.
- Historical RENTAL items with no duration snapshot fail closed. No catalog
  lookup/backfill guesses a past commercial term.
- Canonical PAID materialization remains provider-neutral and transaction
  owned: SOURCE keeps its COM-011 purchase/delivery path, while RENTAL creates
  exactly one `CommercePurchase` and one `RentalEntitlement` per order item.
- `RentalEntitlement` uses an opaque public reference and composite foreign
  keys to enforce purchase/customer and purchase/order/product/plan/offer
  identity. Duration is bounded, expiry must follow start, and duplicate
  entitlement per purchase is rejected by the database.
- `starts_at` is canonical verified `paid_at`/`purchased_at`; `expires_at` is
  exactly that timestamp plus the immutable duration. Customer reads report
  effective `EXPIRED` at/after expiry even if the persisted row is still
  `ACTIVE`; optional persistence is idempotent and no scheduler was added.
- Owned APIs `GET /api/v1/customer/rentals[/{reference}]` and local
  `/app/rentals` UI expose only public references, snapshots, duration,
  timestamps, and effective status. Malformed/cross-customer access returns
  `404`; there is no browser self-grant endpoint.
- Migration `c8f3d2a5e1b7` is additive/reversible and chains directly from
  `b7e2c1a4d9f0`; committed COM-011 migration is unchanged.
- Validation PASS: 87 focused SQLite/backend tests (including COM-011
  regression), 3 focused existing webhook retry/status tests, and 2 real
  disposable PostgreSQL constraint/concurrency tests. Fresh PostgreSQL 18
  upgrade, `alembic check`, downgrade to `b7e2c1a4d9f0`, schema-removal
  inspection, re-upgrade, and final check all passed. Backend compileall,
  frontend ESLint, and `tsc --noEmit` passed.
- No provisioning, invite link, Telegram/Bot API call, BotInstance mutation,
  auto-renew, extension, period merge/stack, or invented refund lifecycle.
- COM-008/COM-009 remain `PROSES`; no real DOKU retest was needed.
- No deploy, production access/migration, Payment Bot/9Router change, secret
  access, or Git mutation.

## Previous task: COM-011 — License / Delivery Entitlement V1

- Baseline: `main @ 95fdea9`; worktree clean at task start.
- Added canonical `CommercePurchase` and `SourceDeliveryEntitlement` records
  for SOURCE_CODE order items only after canonical order/payment `PAID`.
- Database-enforced relational integrity uses portable composite UNIQUE targets
  and composite foreign keys for order/customer, item/order, payment/order,
  purchase/customer/catalog identity, and entitlement/release product-plan
  grants. No subquery `CHECK` is used.
- Grant runs from the provider-neutral post-payment boundary, not from browser,
  return URL, provider adapter, or a public mutation endpoint. Order row lock +
  unique order-item/purchase constraints make repeat/concurrent grant
  idempotent.
- Added versioned `SourceArtifactRelease` metadata and explicit
  entitlement-release grants. Artifact identifiers are logical/sanitized, not
  raw paths; ZIP bytes and credentials are not stored in PostgreSQL.
- Customer-owned API and `/app/purchases` UI expose only public references,
  catalog snapshots, state, timestamps, version, and optional checksum.
  Reads revalidate the complete canonical ownership chain; cross-customer or
  corrupt chains fail closed before storage and retired releases are excluded.
- Storage provider remains undecided. `SourceArtifactStorage` is an interface
  only; metadata reports unavailable and the gated download endpoint returns
  `503` rather than inventing a ZIP or leaking a path.
- Migration `b7e2c1a4d9f0` is additive/reversible. Disposable PostgreSQL 18 fresh
  upgrade/check, six direct relational attacks, concurrent two-session grant,
  downgrade to `c4a91f2e7b60`, re-upgrade, and final check PASS; the disposable
  cluster was removed.
- Focused backend: 28 COM-011 SQLite tests (FK enforcement enabled; six direct
  mismatch attacks + corrupt-chain storage guard included) and 111
  webhook/checkout/customer regression PASS; PostgreSQL relational + race 2
  PASS. Frontend was unchanged by FIX 2; prior lint and `tsc --noEmit` remain.
- COM-011 did not implement RENTAL. COM-012 now supplies the commercial rental
  entitlement only; real provisioning remains deferred. License terms,
  update/support policy, artifact build process, and storage adapter remain
  explicit future decisions.
- No deploy, production access/migration, real DOKU call, Telegram live action,
  Payment Bot/9Router change, secret access, or Git mutation.

## Previous task: DEPLOY-001 — Environment Contract Finalization

- Reconcile repository deployment contracts with the owner-supplied production
  baseline `main @ 0769c2f` and migration head `c4a91f2e7b60`.
- Current production is split: Netlify serves `viralinmas.biz.id`; VPS Nginx
  serves `api.viralinmas.biz.id` and proxies FastAPI on `127.0.0.1:8000`.
- PM2 runtime inventory supplied by owner: `payment-bot`, `9router`,
  `viralinmas-api`, and dedicated `viralinmas-login-bot`. This task changes no
  Payment Bot or 9Router configuration/runtime.
- Customer login production runtime is operational through
  `backend/scripts/run_customer_login_bot.py`; the public frontend uses the
  non-secret `NEXT_PUBLIC_CUSTOMER_LOGIN_BOT_USERNAME` setting.
- DOKU sandbox create and the staging checkout page are operational; QRIS and
  e-wallet options are visible. A real `SUCCESS` notification reaching the
  webhook and producing canonical `PAID` remains unproven, so COM-008/COM-009
  remain `PROSES`.
- This task edits repository contracts only. It performs no deploy, service
  restart, production migration, live Telegram/payment action, secret read, or
  Git mutation.
- `deploy/scripts/deploy-production.sh` is now isolated to the current Web VPS
  side: Web repository update, `web.env`, backend dependency/migration/backup,
  `viralinmas-api`, and `viralinmas-login-bot`. Netlify remains external;
  Payment Bot, 9Router, and legacy PM2 frontend are explicitly excluded.

## Previous task: COM-010 — Public Checkout + Commerce Payment Orchestration V1

- Baseline: `feat/com-010-public-checkout-v1 @ 737c655`, immediately after
  merged COM-009; Git state was clean at task start.
- Public checkout API: authenticated customer `POST /api/v1/checkout` and
  owned status `GET /api/v1/checkout/{order_reference}`. Anonymous checkout is
  intentionally refused because canonical customer identity is Telegram +
  HttpOnly customer session; no duplicate anonymous identity/PII model was
  invented.
- Request accepts only `product_slug`, `offer_slug`, and a client idempotency
  key. Price, currency, product/plan/offer identity, RENTAL/SOURCE type, and
  immutable item snapshot are re-derived from active catalog rows. Extra
  `price`, `unit_amount`, or `provider` fields are rejected.
- Order + payment orchestration reuses the canonical order/payment services in
  one transaction. Customer-scoped deterministic request ids, customer row
  locking, unique DB indexes, and provider idempotency prevent duplicate active
  orders/payments under retry/race. A replay after verified PAID is also a safe
  no-op.
- Provider selection is server-only: both generic gateway gate and sandbox
  mode must be enabled, and V1 allowlists exactly `DOKU_CHECKOUT_SANDBOX`.
  KlikQRIS remains unchanged and is not promoted to primary.
- DOKU adapter returns its already-validated HTTPS checkout URL through the
  neutral provider result. The URL is persisted for idempotent replay in new
  nullable `commerce_payments.checkout_url`; public responses revalidate the
  exact DOKU sandbox/staging hostname and never expose raw provider payload,
  provider id, signature, credential, or request id.
- Canonical `synchronize_order_from_verified_payment` transition is shared by
  verified webhook processing: PAID payment can move only an
  `AWAITING_PAYMENT` order to PAID; duplicate PAID is idempotent; terminal
  orders are never resurrected; browser return/status cannot invoke it.
- Frontend: `/products/[slug]` → `/checkout/[productSlug]?offer=...` → Telegram
  login when needed → server checkout → validated DOKU URL. `/checkout/return`
  is informational and routes to `/checkout/status/[orderReference]`, which
  polls owned backend state and declares success only when both payment and
  order are canonically PAID. Pending/failed/expired/error/loading states and
  legal/refund links are present and mobile responsive.
- Public-storefront mode permits checkout routes while existing `/admin`,
  `/login`, and `/app` redirects remain intact. No private route was exposed.
- Migration `c4a91f2e7b60` is additive/reversible and chains from COM-009 head
  `e6d2a70c9b13`; fresh PostgreSQL upgrade/check, downgrade/upgrade, and column
  presence were proven on disposable `viralinmas_com010_test` at loopback
  `:55432`, then the database was dropped.
- Automated evidence: COM-010/backend/frontend/commerce focused regression
  **181 passed**; post-fix payment/webhook/checkout focus **112 passed**;
  PostgreSQL race **1 passed** (two concurrent identical requests → one order,
  one payment, one provider create); full backend **1573 passed / 21 skipped**;
  compileall PASS; frontend lint PASS; `tsc --noEmit` PASS; normal and
  `public-storefront` production builds PASS (46 routes).
- Browser automation via the available Computer Use skill: product → checkout
  navigation PASS; correct Basic Rental/Rp20.000 API data PASS; unauthenticated
  Telegram login boundary PASS; owned status route requires login PASS;
  return-without-reference explicitly does not claim payment success PASS;
  mobile viewport 390×844 CTA/legal visibility PASS.
- No production deploy, DNS, Netlify, VPS, real money, live Telegram,
  fulfillment/provisioning, Payment Bot repository, secret inspection, or Git
  mutation.

## Previous task: PUB-005 — Public Pricing + Sales Policy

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
- COM-009 **PROSES** (V1 local coded + automated proof; real notification end-to-end belum)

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
- COM-009: PROSES (V1 automated proof DONE; real notification end-to-end belum)
- AUTH-011: PROSES (tetap)
- PUB-005: DONE — Public Pricing + Sales Policy implemented and validated
- Area 10: PROSES

## DECISIONS

Dedicated Platform/Login Bot decision is locked in `docs/project/DECISIONS.md`; Payment Bot remains excluded from customer auth.

## Previous task: LEGAL-001 — Public Legal & Business Policies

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

## Previous task: COM-009 — DOKU Webhook Signature + Idempotency V1

Scope: DOKU Checkout payment notifications (webhooks) for the platform
commerce domain (WEB). Provider-specific parsing/verification → provider-
neutral decision/idempotency → one canonical `CommercePayment` transition.

### Architecture

    DOKU notification (raw bytes + documented headers)
        → `doku_checkout_notification.py`        parse + signature verify
        → `commerce_payment_webhook_service.py`  neutral decision + durable dedupe
        → `CommercePayment`                     canonical transition (PAID only)

No DOKU parsing lives in generic domain code; the neutral layer only accepts
an already-normalized `ProviderWebhookEvent`.

### Official DOKU contract used (read 2026-09-23)

Sources: developers.doku.com → `Notification`, `HTTP Notification Sample -
Non SNAP`, `Signature Component from Request Header`, `Best Practice`,
`Retry Notification`, plus docs.doku.com → `Configure Notifications` /
`Expired Notification`.

- `POST` JSON to the merchant Notification URL.
- Headers: `Client-Id`, `Request-Id` (unique, max 128 chars, generated by
  DOKU "to make sure no duplicate notification"), `Request-Timestamp` (UTC
  ISO8601), `Signature`.
- Signature component (one per line, no trailing escape): `Client-Id`,
  `Request-Id`, `Request-Timestamp`, `Request-Target` (= path of the
  merchant Notification URL), `Digest` (= base64 SHA-256 of the JSON body,
  POST only) → HMAC-SHA256 base64 with the Secret Key from DOKU Back Office,
  prefixed `HMACSHA256=`.
- Body (mandatory): `order.invoice_number`, `order.amount`,
  `transaction.status`; plus `transaction.date`,
  `transaction.original_request_id`, `service.id`, `acquirer.id`,
  `channel.id`. Parse non-strictly — DOKU may add fields.
- Documented `transaction.status` values: `SUCCESS`, `FAILED`, `PENDING`,
  `EXPIRED` (CIMB VA), `REFUNDED`, `VOIDED` (Cards).
- Acknowledgement: HTTP `2xx`, otherwise 3 retries at 30 minutes, 6 hours,
  12 hours after the original attempt.
- Checkout-specific guidance: **ignore `transaction.status=FAILED`** (the
  customer may switch payment method) → recorded, never applied.

### Documented ambiguities — fail closed, never guessed

- The notification body has **no documented currency field** → currency is
  only asserted when a provider actually declares one; a declared mismatch
  rejects with no mutation.
- No documented `Request-Timestamp` freshness window, while retries at 6h/12h
  are documented → **no freshness gate** (a window would break real retries).
  Replay protection = the authenticated unique `Request-Id` + durable unique
  index. Timestamp presence/format is still validated (malformed → reject).
- `Request-Target` depends on the URL registered at DOKU → optional
  `DOKU_NOTIFICATION_PATH` override for path-rewriting proxies; empty by
  default so the incoming path (the documented definition) is used.
- The Checkout **Expired** notification uses a separate configured URL and
  its body schema is not published on the pages read → not implemented as a
  transition; `EXPIRED` arriving on the standard notification is recorded
  only. No refund/chargeback lifecycle is invented (canonical states have
  no refund/void representation).

### Endpoint

`POST /api/v1/commerce/webhooks/doku` (dedicated provider route):

- No customer/admin session: the route declares only `get_db`, has no route-
  level dependencies, and is excluded from OpenAPI; GET/PUT/PATCH/DELETE →
  405; no generic "mark paid" route exists anywhere.
- Fail closed by default: `DOKU_WEBHOOK_ENABLED=false` → 404 with zero
  processing; enabled without a provisioned `DOKU_SECRET_KEY` → 503;
  bounded body via `DOKU_WEBHOOK_MAX_BODY_BYTES` (default 64 KiB → 413).
- Responses carry only a fixed reason token — never a secret, raw
  `Signature`, or provider payload (asserted by tests).
- Exempt from the browser CSRF middleware (machine-to-machine; authenticity
  comes from the provider signature); CSRF for every other route is
  untouched and still rejects a foreign Origin with 403.

### Idempotency / database

- New table `commerce_payment_webhook_events`, migration `e6d2a70c9b13`
  (additive only; single alembic head; downgrade drops only its own objects).
- Unique index `(provider_code, provider_event_id)` is the concurrency-safe
  dedupe key derived from the authenticated DOKU `Request-Id` — never a
  random key, never an in-memory cache. FK → `commerce_payments`; amount
  check constraints mirror `commerce_payments`.
- Stored: provider event id, invoice, verbatim + normalized status, outcome,
  amount/currency, SHA-256 payload digest, request/transaction timestamps,
  service/channel id, `applied_at`. **Never stored:** secret key, raw
  `Signature` header, credentials, raw body (it may contain customer PII).
- Duplicate delivery → 200 acknowledged with zero side effects. Same event
  id reused with a different invoice/status → 409 conflict, no mutation.
  A lost insert race (`IntegrityError`) rolls back and resolves as duplicate.
  Row lock (`FOR UPDATE`) serializes concurrent deliveries per payment.

### Status mapping (canonical)

| DOKU `transaction.status` | neutral | effect |
|---|---|---|
| `SUCCESS` | PAID | → `PAID` only from INITIATED/PENDING after every identity check; already PAID → idempotent no-op; terminal → recorded only |
| `PENDING` | PENDING | recorded, no transition (never forges PAID) |
| `FAILED` | FAILED | recorded, no transition (DOKU Checkout: ignore FAILED) |
| `EXPIRED` | EXPIRED | recorded, no transition (separate Expired URL not implemented) |
| `REFUNDED`, `VOIDED` | UNMAPPED | recorded, no transition (no canonical refund/void state) |
| anything else | UNKNOWN | fail closed: recorded, no transition |

### Validation (COM-009)

- Focused `test_commerce_payment_webhook_doku.py`: **83 passed** — official
  signature component layout + independent-signer fixtures (valid, invalid,
  tampered body, missing/blank/malformed header, malformed timestamp,
  wrong Client-Id, documented 20h-late retry accepted); identity (unknown
  reference 404, wrong provider, reference mismatch, amount mismatch,
  currency mismatch when declared, malformed documented body); status
  (PENDING/FAILED/EXPIRED/unknown never forge PAID, verified SUCCESS → PAID,
  stale non-success cannot downgrade PAID, terminal never resurrected,
  duplicate SUCCESS on PAID is a no-op); idempotency (same event twice → one
  transition + one row, duplicate across a process/engine restart,
  deterministic lost-insert-race recovery, 2-thread concurrent duplicate →
  exactly one APPLIED + one DUPLICATE, reused id → 409); API (200 ack
  contract, 401/400/404/409/413/503/disabled-404, no session, no secret or
  signature in any response, CSRF exemption, no mark-paid route, schema has
  no credential-like column).
- Gated `test_commerce_payment_webhook_postgres.py` (project PostgreSQL
  pattern): **RAN and PASSED on the dedicated local dev cluster
  `127.0.0.1:55432` (PostgreSQL 18.4)** — 2 passed, repeated 4× stable:
  identical event id → one `paid-transition-applied` + one `duplicate-event`
  with exactly **1 event row / 1 effective transition**; distinct event ids →
  one `paid-transition-applied` + one `no-transition-needed` with 2 audit rows
  and still **1 effective transition**. Existing PG-gated commerce test
  (`test_concurrent_prepare_exactly_one_wins`) also PASSED (3 passed total).
- **PG gate finding (fixed, strengthened):** the locked read kept a stale
  in-memory payment — after `SELECT … FOR UPDATE` returns the committed row,
  SQLAlchemy does not overwrite an already-loaded instance, so a session that
  touched the payment earlier could apply a *second* transition (or miss a
  terminal state committed by the winner). Live probe proved it, then
  `_payment_locked` was given `populate_existing=True` so the decision always
  follows the authoritative committed row. Signature, idempotency, identity,
  PAID and terminal guards were **not** weakened — only the freshness of the
  row they read. Also fixed two harness bugs in the PG test itself (outcomes
  keyed by thread tag instead of the shared event id; per-call unique seed
  values for the unique `customers.telegram_user_id` / `products.slug`).
- Alembic on the same cluster: real chain ran to head
  (`e6d2a70c9b13`, single head), schema inspected, `downgrade -1` + re-upgrade
  verified (48 sibling tables untouched), and a duplicate insert was
  empirically **rejected** by `ux_commerce_payment_webhook_events_provider_event`.
  Disposable DBs dropped afterwards.
- Regressions: DOKU adapter + KlikQRIS + gateway spike + commerce order/
  payment + customer commerce + public catalog: **97 passed**.
- Full backend: **1556 passed / 20 skipped / 0 collection errors** (baseline
  1473 passed / 19 skipped).
- `compileall`: PASS.
- Alembic: single head `e6d2a70c9b13`; upgrade **and** downgrade SQL
  generated and executed on a disposable DB — one `CREATE TABLE` (nothing
  else touched), reverses cleanly, unrelated sentinel table untouched.
  **No production migration.** (The full chain itself requires PostgreSQL
  because a pre-existing migration uses `JSONB` — unchanged by this task.)
- `git diff --check`: PASS.

### Proof split (explicit)

- **Automated webhook/security/idempotency proof: DONE** (tests above).
- **Real provider notification proof: NOT DONE.** A real DOKU notification
  needs a publicly reachable callback URL. No tunnel, no deployment, no DNS/
  VPS mutation was performed → deferred to the deployment/live sandbox gate.
  The DOKU simulator is browser-based and cannot deliver a notification to a
  local endpoint automatically, and no owner manual payment is required in
  this batch.
- **Historical COM-009 boundary:** COM-009 only moved `CommercePayment`
  INITIATED/PENDING → PAID. COM-010 later added canonical order sync and
  COM-011 adds SOURCE purchase/entitlement metadata; binary delivery, stock,
  and bot provisioning remain out of scope.

- COM-008: PROSES (tetap)
- COM-009: **PROSES** (automated proof DONE; real notification end-to-end belum)
- AUTH-011: PROSES (tetap)
- PUB-005: DONE (tetap)
- Payment Bot repo: untouched

## DEPLOY-001 detailed reconciliation

- **Actual production baseline:** `main @ 0769c2f` (`fix(deploy): separate web
  and payment runtime environments`). The production PostgreSQL migration head
  is `c4a91f2e7b60`; this task did not run or change a production migration.
- **Actual split topology:** `https://viralinmas.biz.id` is the Netlify public
  storefront. `https://api.viralinmas.biz.id` is the VPS Nginx HTTPS endpoint
  proxying to FastAPI on `127.0.0.1:8000`.
- **Actual PM2 runtime supplied by owner:** `payment-bot`, `9router`,
  `viralinmas-api`, and the dedicated `viralinmas-login-bot`. The login bot runs
  `backend/scripts/run_customer_login_bot.py`; it is separate from `payment-bot`.
  `9router` and Payment Bot runtime/config were not touched.
- **Frontend contract:** Netlify uses `NEXT_PUBLIC_DEPLOYMENT_MODE=public-storefront`,
  `NEXT_PUBLIC_API_BASE_URL=https://api.viralinmas.biz.id/api/v1`, and the
  non-secret `NEXT_PUBLIC_CUSTOMER_LOGIN_BOT_USERNAME` handle. No handle value is
  stored in this repository.
- **DOKU staging evidence supplied by owner:** Checkout sandbox create works, the
  staging checkout is reachable, and both QRIS and e-wallet are displayed in DOKU
  staging. This is staging evidence only.
- **Unproven gap retained:** a real DOKU `SUCCESS` notification progressing to
  canonical `PAID` has not been proven end to end. COM-008 and COM-009 therefore
  remain `PROSES`; mocked/automated proof does not close the live notification
  evidence gap.
- **Contract changes implemented:** added the dedicated `viralinmas-login-bot`
  PM2 process; documented every Customer Telegram Login backend name in the Web,
  split-backend, and local backend templates; retained the frontend public-handle
  name without a value; changed Nginx 1.24 TLS listeners to
  `listen ... ssl http2;`; and updated deployment architecture/runbook documents
  to distinguish the live split from the legacy full-VPS runbook.
- **Environment boundary:** `shared/web.env` remains for FastAPI/Login Bot and
  `shared/payment.env` remains for Payment Bot. They may reference the same
  PostgreSQL instance but must not be the same file. Templates keep secret
  placeholders blank and document only public endpoints/application defaults;
  no deployed values or secrets were read.
- **Validation:** focused deployment/login-bot contracts **13 passed**; PM2
  JavaScript syntax/load PASS; deployment Bash syntax PASS via Git-for-Windows
  Bash; all Nginx templates pass the Nginx 1.24 static syntax contract. The
  local machine has no Nginx binary, so an environment-level `nginx -t` was not
  run. `git diff --check`, `git status --short`, and `git diff --stat` PASS.
- **Safety:** no Git mutation, production deploy/restart, production migration,
  live Telegram action, Payment Bot change, 9Router change, or secret access.
