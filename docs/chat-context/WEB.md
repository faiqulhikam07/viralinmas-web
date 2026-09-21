# WEB Chat Context

**Updated:** 2026-09-21
**Status:** DONE / LOCAL VERIFIED — Telegram Customer Login Request V1

## Purpose

Continuity ringkas untuk VIRALINMAS Web/control plane. File ini bukan technical
source of truth.

## Latest verified local checkpoint

- Repository: `C:\dev-vir\viralinmas-web`.
- Branch: `feat/customer-telegram-login-v1`.
- Base: `main @ c341fa8` (`feat(web): add customer session foundation`).
- Migration head: `d4a8e3f1b2c5` (customer_telegram_login_requests).
- Full backend: 1408 passed / 18 skipped.
- Focused Telegram login: 28 passed; focused + related customer/auth/session:
  78 passed.
- Disposable PostgreSQL proof: 4 passed (PostgreSQL 18.4,
  `127.0.0.1:55491`, fresh upgrade ke `d4a8e3f1b2c5 (head)`, schema,
  exactly-one concurrent exchange, expiry-crossing rollback); cluster dihapus.
- Compile and `git diff --check`: PASS.

## Telegram Customer Login Request V1

- Short-lived + single-use login request contract implemented.
- Browser never supplies authoritative Telegram identity (Pydantic extra="forbid").
- PostgreSQL wall-clock expiry tetap fail-closed bila TTL terlewati di tengah
  exchange; customer/session/request consumption tetap satu transaksi.
- Trusted proof simulated through internal service in automated tests.
- Telegram live adapter NOT implemented.
- Customer Portal remains PLANNING (frontend/UI not started).

## Authority

Use owner instruction -> actual Git state -> source/tests -> `docs/CURRENT_TASK.md`
-> canonical PRD/Checklist/Architecture/Decisions. This file only helps
continuity; refresh dynamic facts from the repo.

## Next

- Active task completed locally; no commit/push performed.
- Payment = reference integration STAGE 4.
- Media/Menfess = bot maturation first (PRD final + migration readiness).
- Web integration waits for each bot's migration readiness.
- Rental/source sale remain PLANNING.
- Latest stable: main @ c341fa8.
