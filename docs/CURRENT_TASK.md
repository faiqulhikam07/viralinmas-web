# Current Task

**Status:** PROSES — AUTH-011: Customer Login Frontend Flow V1
**Updated:** 2026-09-21

## Active task: Customer Login Frontend Flow V1 (AUTH-011)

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

## MASTER_CHECKLIST

- AUTH-011: PLANNING -> PROSES
- Area 10: PROSES

## DECISIONS

Dedicated Platform/Login Bot decision is locked in `docs/project/DECISIONS.md`; Payment Bot remains excluded from customer auth.
