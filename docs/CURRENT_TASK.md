# Current Task

**Status:** DONE / LOCAL VERIFIED — WEB — Telegram Customer Login Request V1
**Updated:** 2026-09-21

## Latest stable checkpoint

- Branch (verified locally): `feat/customer-telegram-login-v1`.
- Base: `main @ c341fa8` (`feat(web): add customer session foundation`).

## Active task: WEB — Telegram Customer Login Request V1

- Scope: generic Telegram passwordless login-request flow untuk customer.
- Model `CustomerTelegramLoginRequest` + migration `d4a8e3f1b2c5`.
- Public request endpoint `POST /api/v1/customer/auth/telegram/request`.
- Public exchange endpoint `POST /api/v1/customer/auth/telegram/exchange`.
- Internal trusted verification service `verify_customer_telegram_login_request()`.
- Transactionally safe exchange: customer resolution/creation + CustomerSession + cookie.
- Pemeriksaan TTL memakai wall clock PostgreSQL (`clock_timestamp()`), bukan
  transaction-start `now()`, termasuk saat request melewati expiry di tengah
  exchange.
- Pembuatan session pada exchange memakai service canonical
  `create_customer_session(..., commit=False)`.
- Configurable TTL: `customer_telegram_login_request_ttl_minutes` (default 5 min).
- Telegram live adapter tetap OUT OF SCOPE.
- Customer portal/frontend tetap OUT OF SCOPE.
- Trusted proof disimulasikan melalui internal service di automated tests.

## DONE

- Telegram Customer Login Request V1 = DONE locally on this branch.
- Customer Session & Ownership Foundation V1 = DONE at main @ c341fa8.
- Customer Portal Readiness Audit = DONE at main @ 1a9f5e0.
- Bot Registry Hardening V1 = DONE at main @ 53ef717.
- Bot Registry Readiness Audit = DONE.
- Payment Web control plane broadly DONE.

## VALIDATION

- Focused Telegram login: 28 passed.
- Focused + related customer/auth/session: 78 passed.
- Full backend: 1408 passed / 18 skipped.
- Compile: PASS.
- Disposable PostgreSQL 18.4 pada `127.0.0.1:55491`: fresh upgrade ke
  `d4a8e3f1b2c5 (head)`, schema inspection, concurrent single-use exchange,
  dan expiry-crossing rollback proof = 4 passed; cluster dihentikan dan dihapus.
- `git diff --check`: PASS.
- Frontend: NONE.
- Production/live Telegram: NOT RUN.

## NEXT

- Frontend customer portal login UI (diikuti approval batch terpisah).
- Checkout/gateway/purchase/subscription tetap BLOCKED sampai readiness gates approved.
- Telegram live bot adapter tetap OUT OF SCOPE sampai batch terpisah.
