# Current Task

**Status:** PROSES — COM-008: Payment Provider Access & Sandbox Spike
**Updated:** 2026-09-22

## Active task: Payment Provider Access & Sandbox Spike (COM-008)

- Scope: provider-neutral gateway compatibility spike on top of the
  existing COM-007 `CommercePayment` + Protocol/DTO/registry/service.
- Payment Bot untouched; no live provider call; no credential/secret read.
- GoPay / GoPay Merchant: ACCESS NOT VERIFIED (no validated contract/API
  in repo; compatibility mapping only, no invented endpoints).
- KlikQRIS sandbox: fallback/dev-spike mapping only; sandbox credential
  not available locally (env names absent), so sandbox access NOT VERIFIED.
- Design: neutral create/status/webhook/reference/amount/expiry/
  idempotency/signature mapping in
  `backend/app/services/commerce_payment_gateway.py`, separate from the
  domain service; webhook decision fail-closed; PAID stays unforgable
  from frontend/admin; amount/order identity server-side only.
- Config: `COMMERCE_PAYMENT_GATEWAY_*` names added to
  `backend/.env.example` + `Settings` (disabled/empty by default).
- COM-008 stays PROSES; COM-009 stays PLANNING.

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

## Validation (COM-008 spike)

- Focused: `test_commerce_payment_gateway_spike.py` 7 passed (mocked,
  sandbox-safe: no sandbox credential present locally); related
  `test_commerce_payment_api.py` 16 passed; `test_commerce_order_api.py` +
  `test_customer_commerce_read.py` 28 passed (combined run).
- Full backend: 1437 passed / 19 skipped.
- `alembic check`: NOT VERIFIED (local `.env` points at
  `127.0.0.1:55432/viralinmas_dev`, connection timeout; no migration
  changed in this batch).
- `compileall`: PASS.
- `git diff --check`: PASS.
- Live Telegram: NO. Real payment: NO. Production: NO. Secrets read: NO.
- Payment Bot: untouched.

## MASTER_CHECKLIST

- COM-008: PROSES (tetap; belum DONE — GoPay/KlikQRIS belum tervalidasi)
- COM-009: PLANNING (tetap)
- AUTH-011: PROSES (tetap)
- Area 10: PROSES

## DECISIONS

Dedicated Platform/Login Bot decision is locked in `docs/project/DECISIONS.md`; Payment Bot remains excluded from customer auth.
