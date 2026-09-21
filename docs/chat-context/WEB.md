# WEB Chat Context

**Updated:** 2026-09-21
**Status:** LOCAL VERIFIED — Customer-owned Orders & Payments Read API V1

## Purpose

Continuity ringkas untuk VIRALINMAS Web/control plane. File ini bukan technical
source of truth.

## Latest verified local checkpoint

- Repository: `C:\dev-vir\viralinmas-web`.
- Branch: `feat/customer-commerce-read-v1`.
- Base: `main @ 3de35ce` (`feat(web): add telegram customer login flow`).
- Full backend: 1423 passed / 18 skipped.
- Focused customer commerce read: 15 passed; focused + related
  customer/auth/session/commerce: 93 passed.
- Compile and `git diff --check`: PASS.
- Migration: NONE.

## Customer-owned Orders & Payments Read API V1

- Read-only customer commerce endpoints memakai `get_current_customer`.
- Ownership predicate di SQL: order via `customer_id`; payment via join order.
- Cross-customer detail returns 404 (IDOR-safe, no enumeration).
- Unknown `?customer_id=` diabaikan; output tetap owned (covered by test).
- Customer-specific schemas tanpa internal IDs/request/provider secrets.
- Admin commerce APIs unchanged.
- No checkout/gateway/webhook/purchase/subscription/download.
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
- Latest stable: main @ 3de35ce.
