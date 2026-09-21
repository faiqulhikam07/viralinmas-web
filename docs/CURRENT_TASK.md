# Current Task

**Status:** LOCAL VERIFIED — WEB — Customer Portal Shell V1
**Updated:** 2026-09-21

## Latest stable checkpoint

- Branch (local): `feat/customer-portal-shell-v1`.
- Base: `main @ 1e2b2be` (`feat(web): add customer commerce read api`).

## Active task: WEB — Customer Portal Shell V1

- Scope: Customer-owned READ-ONLY portal frontend memakai customer APIs.
- Routes implemented:
  - `/app` — overview (profile, counts, recent orders/payments)
  - `/app/orders` — order list
  - `/app/orders/[orderReference]` — order detail
  - `/app/payments` — payment list
  - `/app/payments/[paymentReference]` — payment detail
- Customer boundary: separate from admin UI/auth.
- Customer auth: `GET /api/v1/customer/me`; 401 renders auth-required state (no redirect to admin `/login`).
- Telegram live login adapter NOT implemented. No fake login.
- Checkout/payment mutation still absent.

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

## NEXT

- Customer Portal = PROSES; shell read-only dan browser QA lokal sudah PASS,
  tetapi login Telegram live dan alur commerce mutasi belum diimplementasikan.
- Checkout/gateway/purchase/subscription tetap BLOCKED sampai readiness gates approved.
- Telegram live bot adapter tetap OUT OF SCOPE sampai batch terpisah.
