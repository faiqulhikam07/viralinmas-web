# WEB Chat Context

**Updated:** 2026-09-23
**Status:** PUB-005 Public Pricing + Sales Policy — DONE

## Purpose

Continuity ringkas untuk VIRALINMAS Web/control plane. File ini bukan technical
source of truth.

## Latest verified local checkpoint

- Repository: `C:\dev-vir\viralinmas-web`.
- Current baseline: `main @ cb5f019` (`fix(commerce): align KlikQRIS adapter with sandbox contract`).
- Stable checkpoint: `main @ c0e09df` (`feat(web): add customer portal shell`).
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

- New target: `viralinmas.biz.id` on Netlify; API at
  `https://api.viralinmas.biz.id/api/v1` through VPS Nginx to
  FastAPI `127.0.0.1:8000`.
- `NEXT_PUBLIC_DEPLOYMENT_MODE=public-storefront` blocks `/admin`, `/login`,
  and `/app`, hides admin portal links, and preserves public catalog/docs/demo.
- Default local/full frontend behavior remains unchanged.
- Netlify config, API-only Nginx templates, split backend env-name template,
  and architecture runbook are preparation artifacts; nothing is deployed.
- Backend CORS and production CSRF remain exact-origin for
  `https://viralinmas.biz.id`; no wildcard or bypass.
- Cookie Domain remains host-only; cross-subdomain authenticated UI is not
  enabled in this public-storefront batch.
- Telegram/payment execution stays disabled; router/9Router and Payment Bot
  are untouched.
- Midtrans storefront readiness is blocked by owner pricing and pending
  privacy/terms/legal review; no price, checkout, or active gateway is claimed.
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
- No redirect to admin `/login`; no fake login; live Telegram remains disabled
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
  V1 runtime is implemented and local-tested. LIVE Telegram execution, real
  bot token, and deployment remain disabled.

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
- COM-008 tetap PROSES (SUCCESS→PAID belum live); COM-009 tetap PLANNING.

## Next

- COM-008 stays PROSES; COM-009 stays PLANNING until a provider path is
  really verified.
- Customer Portal shell is DONE at `main @ c0e09df`.
- Trusted proof API and Login Bot runtime V1 are implemented/local-tested;
  live Telegram token provisioning and deployment remain a separate future
  enablement step.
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
