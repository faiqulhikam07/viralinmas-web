# WEB Chat Context

**Updated:** 2026-09-25
**Status:** RENT-004 = PROSES — RENT-004A provisioning control-plane/job contract V1 (DONE — LOCAL)

## Purpose

Continuity ringkas untuk VIRALINMAS Web/control plane. File ini bukan technical
source of truth.

## Current production context

- Repository: `C:\dev-vir\viralinmas-web`.
- Current repository baseline: `main @ 0769c2f`; production database migration
  head reported by owner: `c4a91f2e7b60`.
- `viralinmas.biz.id` is the Netlify public storefront;
  `api.viralinmas.biz.id` is VPS Nginx → FastAPI `127.0.0.1:8000`.
- Current PM2 inventory supplied by owner: `payment-bot`, `9router`,
  `viralinmas-api`, and dedicated `viralinmas-login-bot`.
- Customer login runtime is operational through
  `backend/scripts/run_customer_login_bot.py`. Netlify supplies the public bot
  handle via `NEXT_PUBLIC_CUSTOMER_LOGIN_BOT_USERNAME`; no value or secret is
  recorded in the repo.
- DOKU sandbox create works and the reachable staging checkout displays QRIS
  and e-wallet. Real `SUCCESS` → webhook → canonical `PAID` remains unproven;
  COM-008 and COM-009 remain `PROSES`.

## RENT-003 — BotInstance release tracking V1

- Baseline `main @ 41c894b`; local migration head `d9a4e6f1b2c3` follows
  COM-012 `c8f3d2a5e1b7`.
- Database composite identity proves that `BotInstance.release_id` belongs to
  the same `definition_id`. Structured append-only release history also binds
  instance, from-release, and to-release to that same definition.
- OWNER can explicitly select or switch to an active same-definition release.
  Active non-current selection remains allowed for deliberate rollback/manual
  choice. Same-target retries make no new history/audit event; ADMIN is read
  only. Row locking plus relational constraints protects concurrent retries.
- Instance reads/UI distinguish selected release from definition current
  release and report `UNASSIGNED`, `CURRENT`, `NON_CURRENT`, or
  `INACTIVE_SELECTED`. Changing current or deactivating a selected historical
  release never silently moves an instance.
- These values are control-plane selections only. They do not mean deployed,
  installed, running, or successfully upgraded. No provisioning/runtime call,
  token/config intake, filesystem action, Telegram API action, or payment
  webhook integration was added.
- Evidence split: VERIFIED = implementation, SQLite 42, code review, 2 new PG
  race tests present. PENDING = execution of those 2 newest PG race tests and
  final PG migration roundtrip after latest fix.
- RENT-004A DONE (LOCAL): provider-neutral `BotProvisioningJob` control-plane
  contract only, immutable snapshot, one-active-per-entitlement, PENDING +
  cancel-PENDING, no runtime/BotInstance creation; migration `a4f1c2d3e5b6`;
  SQLite 17 + regression 57 PASS; PG provisioning tests present but NOT run.
  RENT-004 stays PROSES; RENT-005 secure token intake remains `PLANNING`.
  COM-012 remains entitlement-only and does not auto-create BotInstances.
- Checklist COM-013/014 now reflects implemented/operational customer login
  and session evidence. COM-015/016 reflect local implementation only because
  public-storefront production still blocks `/app`.
- No production access/migration, deploy, Payment Bot/9Router mutation,
  Telegram/live mutation, secret read, or Git mutation.

## COM-012 — Rental entitlement V1

- Baseline `main @ d378c8a`; local migration head is `c8f3d2a5e1b7`, chained
  directly from committed COM-011 head `b7e2c1a4d9f0`.
- New order creation copies RENTAL `duration_days` from server-owned catalog
  data into the immutable order item. RENTAL uses the existing catalog validity
  bound of 1..3650 days; SOURCE is
  always `NULL`; client input cannot choose the duration.
- Historical RENTAL rows without a snapshot fail closed and are not inferred
  from today's catalog. Any evidence-backed backfill remains separate.
- Provider-neutral PAID materialization now routes immutable items: SOURCE
  keeps COM-011 behavior; RENTAL creates one existing `CommercePurchase` plus
  one `RentalEntitlement`. The whole payment/order/purchase/entitlement flow
  remains in the webhook transaction.
- Rental rows bind purchase/customer/order/product/plan/offer using composite
  database foreign keys and are unique per purchase. Order locking and unique
  constraints make retry/concurrent webhook delivery idempotent.
- Rental starts at verified canonical `paid_at`/`purchased_at`, expires at that
  instant plus the snapshot duration, and is effectively EXPIRED at or after
  expiry even without a scheduler. Optional persistence is idempotent; no
  worker/cron/runtime was added.
- Owned reads are `GET /api/v1/customer/rentals` and
  `GET /api/v1/customer/rentals/{reference}`; local UI is `/app/rentals`.
  Responses omit numeric IDs/provider/provisioning data and cross-customer or
  malformed references fail as `404`. Public-storefront `/app` blocking is
  unchanged.
- No real bot/Telegram provisioning, invite link, BotInstance action,
  auto-renew, extension, period merge/stack, or fake success was added.
- Validation: focused backend/COM-011 regression 87 PASS; existing webhook
  retry/status focus 3 PASS; disposable PostgreSQL 18 fresh upgrade/check,
  direct constraint + two-session concurrency 2 PASS, downgrade/removal
  inspection/re-upgrade/final check PASS; compileall, frontend ESLint, and
  `tsc --noEmit` PASS.
- COM-008/COM-009 remain PROSES. No production access/migration, deploy, real
  DOKU call, Payment Bot/9Router mutation, secret read, or Git mutation.

## COM-011 — Source delivery entitlement V1

- Baseline `main @ 95fdea9`; migration head in this local batch is
  `b7e2c1a4d9f0` over deployed `c4a91f2e7b60`.
- `CommercePurchase` is created per immutable SOURCE order item only when the
  order and exactly one matching payment are canonical `PAID`.
- `SourceDeliveryEntitlement` binds customer/order/purchase/product/plan/offer;
  order locking plus unique constraints make retries/concurrency idempotent.
- Portable composite UNIQUE + foreign-key constraints make wrong
  order/customer, item/order, payment/order, entitlement/purchase, and
  entitlement/release product-plan combinations fail at the database layer on
  both SQLite and PostgreSQL. No subquery CHECK is used.
- Version metadata lives in `SourceArtifactRelease`; explicit grant rows prevent
  future versions from being silently assigned before update policy exists.
- Artifact references are strict logical identifiers, never raw filesystem
  paths. API omits internal reference/storage details and revalidates the full
  customer→entitlement→purchase→order→item→grant→release chain; corrupt or
  cross-customer chains fail closed before storage.
- Customer read UI is `/app/purchases`. No storage provider is selected, so the
  secure download boundary fails closed (`download_available=false`, verified
  endpoint `503`) and no fake ZIP is produced.
- Rental provisioning after the COM-012 commercial entitlement, license/update/
  support policy, artifact sanitization build, storage adapter,
  refund/revocation effects, and deployment remain separate.
- Validation after relational FIX 2: COM-011 SQLite 28 PASS (FK enabled, six
  direct mismatch attacks + defense-in-depth storage guard); related
  webhook/checkout/customer 111 PASS; disposable PostgreSQL 18 fresh upgrade,
  Alembic check, direct relational attacks + concurrent grant 2 PASS,
  downgrade/re-upgrade/final check PASS. Frontend unchanged by FIX 2.
- No production access/deploy, real DOKU call, Telegram live action, Payment
  Bot/9Router mutation, secret read, or Git mutation.

## Latest verified local checkout checkpoint

- COM-010 adds customer-session checkout, server-derived offer price/snapshot,
  configured DOKU sandbox orchestration, owned status UI, and verified
  payment→order synchronization. Anonymous identity is not supported or
  bypassed.
- Full backend: 1573 passed / 21 skipped; focused 181 + post-fix 112; COM-010
  PostgreSQL race 1 passed on disposable DB; frontend lint/TypeScript/build
  and public-storefront build PASS (46 routes); browser checkout/mobile/security
  smoke PASS.
- Earlier customer-portal checkpoint: `main @ c0e09df`
  (`feat(web): add customer portal shell`).
- Full backend: 1423 passed / 18 skipped.
- Focused customer commerce read: 15 passed; focused + related
  customer/auth/session/commerce: 93 passed.
- Focused customer regression: `50 passed`.
- Frontend lint: PASS; `tsc --noEmit`: PASS; build: PASS.
- Browser QA lokal: PASS pada desktop `1440x900`, tablet `768x1024`, dan
  mobile `390x844`, memakai PostgreSQL serta dua customer sintetis disposable.
- Compile and `git diff --check`: PASS.
- Migration: customer Telegram proof event replay table added in active batch.

## Public commerce split deployment

- Current topology: `viralinmas.biz.id` on Netlify; API at
  `https://api.viralinmas.biz.id/api/v1` through VPS Nginx to
  FastAPI `127.0.0.1:8000`.
- `NEXT_PUBLIC_DEPLOYMENT_MODE=public-storefront` blocks `/admin`, `/login`,
  and `/app`, hides admin portal links, and preserves public catalog/docs/demo
  plus `/checkout/*` (checkout itself authenticates through the API session).
- Default local/full frontend behavior remains unchanged.
- Netlify storefront, VPS API, and dedicated customer-login process are
  deployed and operational according to owner-provided production evidence.
  Repository templates remain value-free contracts and are not proof of secret
  values or authorization for a new deploy.
- `deploy/scripts/deploy-production.sh` is isolated to the current Web VPS
  workflow: Web repository, `web.env`, backend backup/migration/dependencies,
  `viralinmas-api`, and `viralinmas-login-bot`. It does not operate the Netlify
  storefront, Payment Bot, 9Router, or legacy PM2 frontend.
- Backend CORS and production CSRF remain exact-origin for
  `https://viralinmas.biz.id`; no wildcard or bypass.
- Cookie Domain remains host-only. Checkout uses credentialed requests from
  the exact allowed frontend origin to the API host; no Domain widening.
- Customer Login Bot live execution is operational; unrelated Telegram
  execution gates are not changed by this task. Router/9Router and Payment Bot
  config/runtime remain untouched.
- DOKU sandbox is the allowlisted checkout provider and create/staging access
  works. The repository templates remain fail-closed; actual values stay only
  in restricted environments.

## COM-010 — Public Checkout V1

- `POST /api/v1/checkout`: customer session required; input has product/offer
  slugs + idempotency key only; extra price/provider input rejected.
- `GET /api/v1/checkout/{order_reference}`: customer-owned lookup, cross-owner
  404, no numeric/public enumeration surface, no status mutation.
- Catalog hierarchy and positive price are re-read server-side; inactive or
  missing product/plan/offer and missing/invalid price fail closed.
- One transaction creates DRAFT snapshot, submits to AWAITING_PAYMENT, creates
  one CommercePayment, calls the server-configured provider, validates and
  persists the safe checkout URL. Retry/race is idempotent.
- Only verified provider evidence can set payment PAID. One canonical sync
  service then sets the order PAID; stale/duplicate events cannot downgrade it.
- Browser return is informational; the status page polls canonical backend
  state and never derives success from query parameters or session storage.
- Migration head: `c4a91f2e7b60` (`commerce_payments.checkout_url`, nullable,
  additive, reversible). Disposable PostgreSQL fresh-chain/check + race proof
  passed and DB was removed.
- COM-010's implementation batch itself performed no production mutation,
  real-money action, fulfillment, Payment Bot change, secret read, or Git
  mutation. Production was enabled later by owner-controlled operations.
- Evidence: 23 focused deployment/CORS/catalog tests PASS; frontend lint,
  `tsc --noEmit`, and isolated public-storefront production build PASS;
  browser QA public desktop/mobile + private-route blocking PASS.

## PUB-005 — Public Pricing + Sales Policy (DONE, fix batch applied)

- Frontend lint: PASS. `tsc --noEmit`: PASS. Production build: PASS (41 pages).
- Browser QA desktop + mobile on `/products/payment-bot`: PASS.
- All 6 prices verified correct via automated test: Basic Rp20K/Rp200K, Pro Rp50K/Rp500K, Ultimate Rp75K/Rp990K.
- Pricing sourced from catalog/domain data (`ProductOffer.price`), zero hardcoded
  prices in React components.
- Support wording: owner-approved only ("support teknis tersedia selama masa rental",
  "laporan kendala dapat dikirim 24/7", "penanganan mengikuti prioritas dan
  tingkat kendala"). No 24/7 human response implication.
- `test_public_offer_presentation.py` updated to allow owner-authorized pricing
  while blocking checkout/commerce paths.
- Migration `f7a8b9c0d1e2`: non-destructive nullable Integer add_column, chains
  from existing HEAD `f5b7d9e1c3a8`. Multiple heads (8) pre-existing.
- Focused catalog tests: 28 passed. Full backend: 1473 passed / 19 skipped, 0 collection errors.
  compileall: PASS. `git diff --check`: PASS.
- DOKU/KlikQRIS untouched. Payment Bot repo untouched. No checkout/payment flow.
- Files: 13 modified + 1 untracked (migration), all PUB-005 related.
- Git mutation: NONE.

## Customer-owned Orders & Payments Read API V1

- Read-only customer commerce endpoints memakai `get_current_customer`.
- Ownership predicate di SQL: order via `customer_id`; payment via join order.
- Cross-customer detail returns 404 (IDOR-safe, no enumeration).
- Unknown `?customer_id=` diabaikan; output tetap owned (covered by test).
- Customer-specific schemas tanpa internal IDs/request/provider secrets.
- Admin commerce APIs unchanged.
- No checkout/gateway/webhook/purchase/subscription/download.
- Customer Telegram login frontend flow V1 is implemented locally in `/app`:
  it creates a challenge, links to the configured public Login Bot username,
  polls status with bounded retries, and exchanges a verified challenge once.
- Public frontend configuration uses
  `NEXT_PUBLIC_CUSTOMER_LOGIN_BOT_USERNAME`; no token or secret is exposed.
- LIVE Telegram execution, real bot token provisioning, and deployment remain
  disabled.

## Customer Portal Shell V1

- `/app` — overview (profile, counts, recent orders/payments) — IMPLEMENTED
- `/app/orders` — customer-owned order list — IMPLEMENTED
- `/app/orders/[orderReference]` — order detail — IMPLEMENTED
- `/app/payments` — customer-owned payment list — IMPLEMENTED
- `/app/payments/[paymentReference]` — payment detail — IMPLEMENTED
- Customer-specific client: `frontend/lib/customer-portal.ts` (separate from admin `frontend/lib/customer.ts`)
- Customer shell: `frontend/components/customer-app-shell.tsx` (separate from admin `AppShell`)
- Auth: `GET /api/v1/customer/me`; 401 renders auth-required state within portal
- No redirect to admin `/login`; no fake login; live Telegram was disabled
  at this historical local checkpoint and was enabled later for the dedicated
  Customer Login Bot only.
- Logout uses `POST /api/v1/customer/auth/logout`
- Read-only; no mutation buttons
- Currency formatted as IDR; dates formatted consistently
- Responsive: desktop/tablet/mobile; tidak ada horizontal overflow
- Isolasi UI: direct order/payment reference customer lain menghasilkan not-found aman
- Logout mencabut sesi; `/app` sesudah logout menampilkan auth-required tanpa admin UI

## Authority

Use owner instruction -> actual Git state -> source/tests -> `docs/CURRENT_TASK.md`
-> canonical PRD/Checklist/Architecture/Decisions. This file only helps
continuity; refresh dynamic facts from the repo.

## Telegram Customer Trusted Proof API V1

- Browser request: `POST /api/v1/customer/auth/telegram/request` creates a
  short-lived opaque challenge/start parameter.
- Trusted verification: Web implements
  `POST /api/v1/internal/customer-auth/telegram/proofs` using HMAC-SHA256,
  key/bot binding, timestamp skew, raw-body binding, and durable hashed event
  replay protection.
- Browser exchange: `POST /api/v1/customer/auth/telegram/exchange` creates the
  HttpOnly customer session and consumes the request.
- Browser status: `GET /api/v1/customer/auth/telegram/status` returns only
  status and expiry with `Cache-Control: no-store`.
- Proof never creates a CustomerSession; exchange remains the only session
  issuance path.
- Payment Bot was inspected read-only and has no generic callback/signing/
  heartbeat transport. Do not reuse it as the platform login authority.
- Dedicated Platform/Login Bot is owner-locked in `docs/project/DECISIONS.md`;
  V1 runtime is implemented/local-tested and is now operational in production.
  Token/proof material remains outside the repository.

## Admin theme toggle

- Admin `AppShell` now exposes one direct Light/Dark toggle.
- `System` and the appearance popover are removed from runtime and UI.
- The existing `viralinmas-theme-mode` key stores only `light` or `dark`.
- A legacy `system` value is resolved once using the OS preference, then
  replaced with the resulting binary value; later OS changes are ignored.

## COM-008 payment provider adapters (PROSES, not DONE)

- Provider-neutral compatibility spike in WEB domain only:
  `backend/app/services/commerce_payment_gateway.py` (no live call, no
  credential/secret, no Payment Bot touch).
- GoPay / GoPay Merchant: ACCESS NOT VERIFIED (no validated contract/API
  in repo; no invented endpoints).
- KlikQRIS sandbox adapter V1: `klikqris_sandbox_adapter.py` (sandbox-only
  guard, injectable transport, 1..30s timeout, create + status, server-side
  amount/order/reference check, documented `total_amount` payable handling,
  SUCCESS→PAID only from verified provider status, unknown/malformed
  fail-closed, secret redaction, no forged PAID, no frontend/admin mark
  paid, no direct frontend→KlikQRIS, no payment-bot, no production).
- KlikQRIS real sandbox lifecycle: unique create → PENDING and status →
  PENDING proven via adapter + live transport; order/reference valid;
  payable total consistent; secret values never printed/stored.
- KlikQRIS simulator→SUCCESS: NOT proven (no automatable official
  simulator endpoint found; guessed simulate/pay/callback paths 404;
  public docs/login expose no simulator control); SUCCESS→PAID mapping
  covered by mocked tests only; owner manual test not requested; no real
  money.
- Adapter needs mapped: create payment, check status, webhook/callback,
  provider reference, amount, expiry, idempotency, signature verification;
  webhook fail-closed/idempotent; PAID unforgable from frontend/admin;
  amount/order identity server-side.
- Env names (no values): `COMMERCE_PAYMENT_GATEWAY_*` in
  `backend/.env.example` + `Settings` (disabled/empty default).
- Evidence: focused 61 passed (adapter 10 incl. real-contract regression
  + spike 7 + related commerce suites); full backend 1448 passed /
  19 skipped; compileall + `git diff --check` PASS; no schema change so
  no alembic requirement.
- Real-contract adapter fixes: create payload order_id + amount only;
  `data`-envelope unwrap; decimal IDR money parsing; `qris_url`/
  `qris_image` QR payload; env-isolated settings test.

### DOKU Checkout sandbox adapter V1

- DOKU menjadi kandidat provider kedua; KlikQRIS tidak diganti atau diubah.
- Jalur resmi yang dipilih adalah DOKU Checkout non-SNAP karena mendukung
  backend create Checkout dengan `payment_method_types=["QRIS"]`, signed GET
  check-status, dan model credential `Client-Id` + Secret Key. Direct API/SNAP
  QRIS membutuhkan B2B access token, partner/channel/external ID, serta
  merchant/terminal contract tambahan yang belum boleh diasumsikan tersedia.
- `doku_checkout_sandbox_adapter.py`: sandbox URL exact-only, config/env
  fail-closed, `SecretStr`, injectable HTTP transport, bounded timeout,
  signature HMAC-SHA256 + POST digest sesuai bytes request, stable create
  Request-Id, unique status Request-Id, create QRIS-only, dan status mapping
  identity/amount verified.
- Create tidak pernah menghasilkan `PAID`; hanya signed status query DOKU
  `SUCCESS` dengan invoice + amount cocok yang dipetakan ke `PAID`.
  Unknown/malformed/mismatch/network error fail closed.
- Dedicated env names (tanpa nilai): `DOKU_SANDBOX_ENABLED`,
  `DOKU_SANDBOX_BASE_URL`, `DOKU_CLIENT_ID`, `DOKU_SECRET_KEY`,
  `DOKU_REQUEST_TIMEOUT_SECONDS`, `DOKU_PAYMENT_DUE_DATE_MINUTES`, dan
  `DOKU_SANDBOX_MODE`.
- Local mocked contract tests: DOKU 20 PASS (2 original + 2 real-contract regression); combined DOKU/KlikQRIS/gateway/CommercePayment 59 PASS; full backend 1471 passed / 19 skipped; compileall + diff-check PASS.
- Real DOKU sandbox lifecycle **PROVEN**: unique create → HTTP 200 → provider PENDING, payment URL returned (`https://staging.doku.com/checkout-link-v2/...`), status query → PENDING, canonical status PENDING, reference valid, amount valid. Secret values never printed/stored. Simulator (`https://sandbox.doku.com/integration/simulator/`) **tidak dapat diautomasi** (browser-based only); SUCCESS→PAID **belum dibuktikan live**.
- **Real contract fixes**: `payment_method_types=["QRIS"]` tidak boleh dipaksakan (field optional per DOKU docs; menyebabkan "PAYMENT CHANNEL IS INACTIVE") → dibuat optional. Real DOKU sandbox checkout URL menggunakan `staging.doku.com` bukan `sandbox.doku.com` → host allowlist diperluas ke `{"sandbox.doku.com", "staging.doku.com"}`. Regression test ditambahkan.
- COM-008 tetap PROSES (SUCCESS→PAID belum live); COM-009 kini PROSES (V1 automated proof DONE, real notification end-to-end belum).

## Next

- COM-008 stays PROSES; COM-009 stays PROSES until a real DOKU
  notification is observed end-to-end (needs a public callback URL —
  no tunnel/deploy/DNS touched).
- Customer Portal shell is DONE at `main @ c0e09df`.
- Trusted proof API and Login Bot runtime V1 are implemented/local-tested and
  the dedicated production runtime is now operational.
- Complete isolated browser QA for the customer login flow before changing
  AUTH-011 from PROSES.
- Payment = reference integration STAGE 4.
- Media/Menfess = bot maturation first (PRD final + migration readiness).
- Web integration waits for each bot's migration readiness.
- Rental/source sale: DONE via PUB-005 — public pricing and sales policy implemented on storefront.
- Latest stable: main @ c0e09df.

## LEGAL-001 — Public Legal & Business Policies

- Scope: Create public policy pages for the VIRALINMAS Digital storefront.
- Routes added: `/privacy`, `/terms`, `/refund-policy`, `/contact`.
- Owner-approved content used for all policy text. No invented legal terms, contact data, or identity information.
- Contact page shows only VIRALINMAS Digital, business description, and website https://viralinmas.biz.id. No hardcoded Telegram/WhatsApp/email contact values.
- Static revision date used: 23 September 2026.
- All legal pages converted to server components (no "use client") since no browser state or event handlers are needed.
- Footer updated with links: Privacy, Terms, Refund Policy, Contact.
- Public-storefront mode preserves all legal routes; /admin, /login, /app remain blocked.
- No checkout/payment changes, no DOKU/KlikQRIS changes, no Payment-Bot changes, no secrets read, no Git mutation.

## COM-009 — DOKU Webhook Signature + Idempotency V1 (PROSES)

- Endpoint: `POST /api/v1/commerce/webhooks/doku` — dedicated public
  provider route. No session of any kind (route declares `get_db` only,
  no route-level dependencies), excluded from OpenAPI, POST-only (other
  methods 405), and there is no generic "mark paid" route anywhere.
- Fail closed by default: `DOKU_WEBHOOK_ENABLED=false` → 404 and nothing is
  processed; enabled without `DOKU_SECRET_KEY` → 503; body bounded by
  `DOKU_WEBHOOK_MAX_BODY_BYTES` (default 64 KiB → 413). Exempt from the
  browser CSRF middleware as a machine-to-machine call (all other routes
  still reject a foreign Origin with 403 in production).
- Architecture: DOKU parse/verify (`doku_checkout_notification.py`) →
  provider-neutral decision + dedupe (`commerce_payment_webhook_service.py`)
  → `CommercePayment` transition. No DOKU parsing in generic domain code;
  the neutral layer only takes a normalized `ProviderWebhookEvent`.
- Signature = official DOKU non-SNAP contract: component lines `Client-Id`,
  `Request-Id`, `Request-Timestamp`, `Request-Target` (path of the merchant
  Notification URL), `Digest` (base64 SHA-256 of the **raw request bytes**)
  → HMAC-SHA256 base64 with the Secret Key, prefix `HMACSHA256=`, compared
  with `hmac.compare_digest`. Tests sign fixtures with an *independent*
  implementation of the documented formula, so the endpoint is never
  verified against its own signing helper. Documented component layout is
  asserted byte-for-byte.
- Event identity = DOKU `Request-Id` (documented: unique per notification
  "to make sure no duplicate notification") + unique index
  `(provider_code, provider_event_id)` on the new
  `commerce_payment_webhook_events` table (migration `e6d2a70c9b13`,
  additive). No random dedupe key, no in-memory cache.
- Identity gate before any mutation: provider == DOKU, invoice resolves
  exactly one payment, attached `provider_payment_id` matches, amount equals
  the server-side amount, currency only when the provider declares it —
  otherwise reject (4xx) with no mutation and no event row.
- Status: only documented statuses mapped. `SUCCESS` → `PAID` only from
  INITIATED/PENDING after every check (already PAID → no-op; terminal →
  recorded only, never resurrected or downgraded). `PENDING`/`FAILED` /
  `EXPIRED` / `REFUNDED` / `VOIDED` / unknown → recorded **without** any
  transition (DOKU requires Checkout integrations to ignore FAILED; no
  invented refund/void lifecycle). Stale notifications can never downgrade
  PAID.
- Acknowledgement per DOKU: 200 for accepted *and* duplicate (DOKU needs
  2xx, retries at 30m/6h/12h); 401 invalid signature, 400 malformed/
  identity mismatch, 404 unknown reference, 409 conflicting reuse of an
  event id, 413 too large, 503 unconfigured, 404 when disabled.
- Ambiguities documented instead of guessed: no currency field in the
  documented body (assert only when declared); no documented timestamp
  freshness window while retries run to 12h → no freshness gate (replay
  handled by `Request-Id` + unique index); Checkout Expired notification
  uses a separate URL with an unpublished body schema → not implemented.
- Audit storage: provider event id, invoice, verbatim + normalized status,
  outcome, amount/currency, payload SHA-256 digest, request/transaction
  timestamps, service/channel id, `applied_at`. Secret key, raw `Signature`,
  credentials and the raw body (customer PII) are never persisted or logged.
- Validation: focused `test_commerce_payment_webhook_doku.py` **83 passed**;
  regression (DOKU + KlikQRIS + gateway spike + commerce + customer commerce
  + public catalog) **97 passed**; full backend **1556 passed / 20 skipped /
  0 collection errors** (baseline 1473/19); compileall PASS; alembic single
  head `e6d2a70c9b13` with upgrade+downgrade SQL executed on a disposable DB
  (additive, reversible, unrelated tables untouched) — **no production
  migration**; `git diff --check` PASS.
- Gated `test_commerce_payment_webhook_postgres.py` **RAN and PASSED on the
  dedicated local dev PostgreSQL cluster (`127.0.0.1:55432`, PostgreSQL 18.4)**
  against a disposable `*_test` database: 2 passed, repeated 4× stable —
  identical `Request-Id` → exactly one `paid-transition-applied` + one
  `duplicate-event`, **1 event row / 1 effective transition**; distinct event
  ids → one `applied` + one `no-transition-needed`, 2 audit rows, still
  **1 effective transition**. Existing PG commerce test
  (`test_concurrent_prepare_exactly_one_wins`) PASSED too (3 passed total).
- PG gate exposed and fixed a real weakness: the locked read could return a
  stale in-memory payment (SQLAlchemy does not overwrite an already-loaded
  instance after `FOR UPDATE`), allowing a second transition from a session
  that had touched the payment earlier. `_payment_locked` now uses
  `populate_existing=True` so the decision always follows the committed row —
  this strengthens the PAID/terminal guards rather than weakening them. Two
  PG-test harness bugs fixed as well (outcomes keyed by thread tag; unique
  per-call seed values).
- Alembic on PostgreSQL: full real chain to head `e6d2a70c9b13` (single head),
  table/index/FK/CHECK inspected, downgrade + re-upgrade clean (48 sibling
  tables untouched), duplicate insert empirically rejected by
  `ux_commerce_payment_webhook_events_provider_event`. Disposable DBs dropped.
- **Real DOKU notification: NOT proven end-to-end.** It needs a public
  callback URL; no tunnel, no deployment, no DNS/VPS mutation was performed →
  deferred to the deployment/live sandbox gate. The DOKU simulator is
  browser-based and cannot push a notification to a local endpoint; no owner
  manual payment requested in this batch.
- **Historical COM-009 boundary:** that batch stopped at canonical payment
  PAID; COM-010 later added order synchronization and COM-011 now adds SOURCE
  purchase/entitlement metadata. Binary delivery, stock, and bot provisioning
  remain separate and unimplemented.
- Payment Bot repo untouched. No Git mutation.
