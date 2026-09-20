# Current Task

**Status:** PROSES — WEB — Customer Portal Readiness Audit
**Updated:** 2026-09-21

## Latest stable checkpoint

- Branch (verified locally): `audit/customer-portal-readiness`.
- Base: `main @ 53ef717` (`fix(web): harden bot registry heartbeat`).
- This batch is documentation-only. No source/runtime implementation is included.

## Active task: WEB — Customer Portal Readiness Audit

- Scope: audit existing customer, commerce, authentication, frontend, payment
  integration surface, ownership/security, and automated test coverage.
- Deliverable: `docs/audits/CUSTOMER_PORTAL_READINESS_AUDIT.md`.
- Do not create customer auth, checkout, gateway, webhook, portal pages,
  migration, or product policy in this batch.
- CUSTOMER PORTAL remains PLANNING. MEDIA, MENFESS, RENTAL, and SOURCE remain
  at their existing statuses.

## DONE

- Bot Registry Hardening V1 = DONE at main @ 53ef717.
- Bot Registry Readiness Audit = DONE.
- Payment Web control plane broadly DONE.

## PROSES

- WEB — Customer Portal Readiness Audit.

## NEXT

- Owner/TL review of the audit and selection of a separate implementation batch.
- No customer portal implementation before Telegram identity/session and product
  readiness gates are explicitly approved.
