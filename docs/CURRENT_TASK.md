# Current Task

**Status:** Customer Portal Shell V1 = DONE at main @ `c0e09df`.
**Updated:** 2026-09-21

## Active task: WEB — Telegram Customer Live Login Adapter Readiness Audit

- Scope: audit dan desain arsitektur untuk live Telegram proof yang
  menghubungkan login request customer yang sudah ada ke flow exchange.
- Runtime implementation: NONE pada batch ini.
- Live Telegram, production, bot creation, frontend mutation, migration, dan
  perubahan Payment Bot: NONE.
- Routes implemented:
  - `/app` — overview (profile, counts, recent orders/payments)
  - `/app/orders` — order list
  - `/app/orders/[orderReference]` — order detail
  - `/app/payments` — payment list
  - `/app/payments/[paymentReference]` — payment detail
- Customer boundary: separate from admin UI/auth.
- Customer auth shell: `GET /api/v1/customer/me`; 401 renders auth-required state
  (no redirect to admin `/login`).
- Telegram live login adapter belum ada. No fake login.
- Checkout/payment mutation masih absent.

## Audit result

- Existing browser request and exchange contracts are implemented.
- Trusted verification exists as an internal service function, but no
  authenticated bot-to-Web transport exists.
- Recommended V1 is a dedicated platform/login Telegram runtime, not reuse of
  Payment Bot.
- Public status polling is recommended so the browser never receives trusted
  proof data; the exact endpoint and credential provisioning remain owner
  decisions.

## DONE

- Telegram Customer Login Request V1 = DONE at main @ 3de35ce.
- Customer Session & Ownership Foundation V1 = DONE at main @ c341fa8.
- Customer Portal Readiness Audit = DONE at main @ 1a9f5e0.
- Bot Registry Hardening V1 = DONE at main @ 53ef717.
- Bot Registry Readiness Audit = DONE.
- Payment Web control plane broadly DONE.
- Customer Commerce Read API V1 = DONE at main @ 1e2b2be.
- WEB — Customer Portal Shell V1 = LOCAL VERIFIED (frontend implementation dan browser QA).

## VALIDATION

- Focused customer commerce read: 15 passed.
- Focused + related customer/auth/session/commerce: 93 passed.
- Full backend: 1423 passed / 18 skipped.
- Compile: PASS.
- `git diff --check`: PASS.
- Migration: NONE (no PostgreSQL-specific SQL; ordinary joins/equality only).
- Disposable PostgreSQL proof: N/A (no migration, no PG-specific behavior).
- Backend focused customer regression: `50 passed`.
- Frontend lint: PASS.
- Frontend `tsc --noEmit`: PASS.
- Frontend build: PASS; lima route portal terkompilasi.
- Automated browser QA: PASS memakai PostgreSQL disposable dan dua customer sintetis.
  Desktop `1440x900`, tablet `768x1024`, dan mobile `390x844` tidak overflow;
  drawer mobile berfungsi; customer A hanya melihat datanya sendiri; direct reference
  milik customer B menghasilkan not-found aman; logout mencabut sesi; probe 401
  tetap di `/app` dan tidak menampilkan kontrol admin; console error/warning kosong.
- Production/live Telegram: NOT RUN.

## MASTER_CHECKLIST

UNCHANGED.

## DECISIONS

UNCHANGED. Audit recommendation is not an owner/TL-locked architecture
decision.
