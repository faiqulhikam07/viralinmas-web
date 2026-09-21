# WEB Chat Context

**Updated:** 2026-09-21
**Status:** LOCAL VERIFIED — Customer Portal Shell V1

## Purpose

Continuity ringkas untuk VIRALINMAS Web/control plane. File ini bukan technical
source of truth.

## Latest verified local checkpoint

- Repository: `C:\dev-vir\viralinmas-web`.
- Branch: `feat/customer-portal-shell-v1`.
- Base: `main @ 1e2b2be` (`feat(web): add customer commerce read api`).
- Full backend: 1423 passed / 18 skipped.
- Focused customer commerce read: 15 passed; focused + related
  customer/auth/session/commerce: 93 passed.
- Focused customer regression: `50 passed`.
- Frontend lint: PASS; `tsc --noEmit`: PASS; build: PASS.
- Browser QA lokal: PASS pada desktop `1440x900`, tablet `768x1024`, dan
  mobile `390x844`, memakai PostgreSQL serta dua customer sintetis disposable.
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

## Customer Portal Shell V1

- `/app` — overview (profile, counts, recent orders/payments) — IMPLEMENTED
- `/app/orders` — customer-owned order list — IMPLEMENTED
- `/app/orders/[orderReference]` — order detail — IMPLEMENTED
- `/app/payments` — customer-owned payment list — IMPLEMENTED
- `/app/payments/[paymentReference]` — payment detail — IMPLEMENTED
- Customer-specific client: `frontend/lib/customer-portal.ts` (separate from admin `frontend/lib/customer.ts`)
- Customer shell: `frontend/components/customer-app-shell.tsx` (separate from admin `AppShell`)
- Auth: `GET /api/v1/customer/me`; 401 renders auth-required state within portal
- No redirect to admin `/login`; no fake login; no Telegram live adapter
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

## Next

- Customer Portal = PROSES; shell read-only dan browser QA lokal sudah PASS.
- Next: adapter login Telegram live dan commerce mutation tetap batch terpisah.
- Payment = reference integration STAGE 4.
- Media/Menfess = bot maturation first (PRD final + migration readiness).
- Web integration waits for each bot's migration readiness.
- Rental/source sale remain PLANNING.
- Latest stable: main @ 3de35ce.
