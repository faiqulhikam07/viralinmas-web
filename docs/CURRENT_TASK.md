# Current Task

**Status:** PROSES — COM-008: KlikQRIS Real Sandbox Lifecycle Gate
**Updated:** 2026-09-22

## Active task: KlikQRIS Real Sandbox Lifecycle Gate (COM-008)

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

- Focused: 61 passed (`test_klikqris_sandbox_adapter.py` 10 incl. real-
  contract envelope/payload/money regression +
  `test_commerce_payment_gateway_spike.py` 7 +
  `test_commerce_payment_api.py` 16 + order/customer-commerce 28).
- Full backend: 1448 passed / 19 skipped.
- Real sandbox: create PENDING + status PENDING proven via adapter with
  live transport; order/reference valid; payable total consistent;
  simulator→SUCCESS NOT proven (no automatable simulator endpoint).
- Secret values never printed/stored; probe/lifecycle scripts removed.
- `compileall`: PASS. `git diff --check`: PASS. No schema change, so no
  alembic requirement.
- Live Telegram: NO. Real payment: NO. Production: NO. Payment Bot:
  untouched.

## MASTER_CHECKLIST

- COM-008: PROSES (tetap; belum DONE — GoPay/KlikQRIS belum tervalidasi)
- COM-009: PLANNING (tetap)
- AUTH-011: PROSES (tetap)
- Area 10: PROSES

## DECISIONS

Dedicated Platform/Login Bot decision is locked in `docs/project/DECISIONS.md`; Payment Bot remains excluded from customer auth.
