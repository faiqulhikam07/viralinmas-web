# Current Task

**Status:** PROSES — WEB — Fix Light/Dark Theme Toggle
**Updated:** 2026-09-21

## Active task: WEB — Fix Light/Dark Theme Toggle

- Scope: simplify the admin theme control to a direct persisted Light/Dark
  toggle; no System mode or appearance popover.
- Legacy `system` storage is resolved once on load and migrated to a binary
  preference.
- Backend, auth, Telegram, and Payment Bot behavior are unchanged.
- Validation: frontend lint and TypeScript check PASS; browser route was
  reachable on the existing local server, but admin UI acceptance requires an
  authenticated owner session.

## Previous active task: WEB — Customer Telegram Trusted Proof API V1

- Scope: Web-side HMAC proof endpoint, durable replay defense, redacted status,
  and atomic challenge verification.
- Dedicated Platform/Login Bot is the approved future caller; Telegram runtime
  is not implemented or live.
- Payment Bot remains a separate domain.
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

## Contract result

- HMAC proof transport and durable event replay record are implemented.
- Public status is redacted and no-store.
- Proof never creates CustomerSession; exchange remains the only session
  issuance path.
- Empty/placeholder proof secret fails closed.
- Telegram runtime, bot provisioning, and live Telegram remain out of scope.

## DONE

- Telegram Customer Login Request V1 = DONE at main @ 3de35ce.
- Customer Session & Ownership Foundation V1 = DONE at main @ c341fa8.
- Customer Portal Readiness Audit = DONE at main @ 1a9f5e0.
- Bot Registry Hardening V1 = DONE at main @ 53ef717.
- Bot Registry Readiness Audit = DONE.
- Payment Web control plane broadly DONE.
- Customer Commerce Read API V1 = DONE at main @ 1e2b2be.
- WEB — Customer Portal Shell V1 = LOCAL VERIFIED (frontend implementation dan browser QA).
- Customer Telegram Trusted Proof API V1 = PROSES.
- WEB — Fix Light/Dark Theme Toggle = PROSES.

## VALIDATION

- Focused customer commerce read: 15 passed.
- Focused + related customer/auth/session/commerce: 93 passed.
- Full backend: 1426 passed / 18 skipped.
- Compile: PASS.
- `git diff --check`: PASS.
- Migration: `f5b7d9e1c3a8` adds the durable proof replay event table.
- Disposable PostgreSQL proof: PASS on native PostgreSQL 18, fresh database,
  port 55452; migration head `f5b7d9e1c3a8` and trusted-proof behavior tests
  passed (2 tests).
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
- Final acceptance related regression: 53 passed.
- Final acceptance compile: PASS.

## MASTER_CHECKLIST

UNCHANGED.

## DECISIONS

Dedicated Platform/Login Bot decision is locked in
`docs/project/DECISIONS.md`; Payment Bot remains excluded from customer auth.
