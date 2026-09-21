# Current Task

**Status:** PROSES — WEB — Customer Session & Ownership Foundation V1
**Updated:** 2026-09-21

## Latest stable checkpoint

- Branch (verified locally): `feat/customer-session-foundation-v1`.
- Base: `main @ 1a9f5e0` (`docs(web): audit customer portal readiness`).

## Active task: WEB — Customer Session & Ownership Foundation V1

- Scope: separate `CustomerSession` and customer auth dependency, internal
  session issuance service, `/api/v1/customer/me`, logout/revoke/expiry, and
  automated ownership/boundary tests.
- Telegram proof-of-control/login/linking is explicitly out of scope.
- No checkout, gateway, webhook, purchase, subscription, portal UI, or product
  policy in this batch.
- CUSTOMER PORTAL remains PLANNING. MEDIA, MENFESS, RENTAL, and SOURCE remain
  at their existing statuses.

## DONE

- Customer Portal Readiness Audit = DONE at main @ 1a9f5e0.
- Bot Registry Hardening V1 = DONE at main @ 53ef717.
- Bot Registry Readiness Audit = DONE.
- Payment Web control plane broadly DONE.

## PROSES

- WEB — Customer Session & Ownership Foundation V1.

## NEXT

- Add Telegram proof-of-control only in a separately approved batch.
- Keep checkout/gateway/purchase/subscription blocked until product and payment
  readiness gates are approved.
