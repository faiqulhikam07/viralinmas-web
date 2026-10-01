# CURRENT TASK

DOMAIN: WEB — AUTH / SECURITY
STATUS: WEB-AUTH-01 VERIFIED ON PR CI — READY FOR MERGE
TASK: WEB-AUTH-01 — Admin Auth Security Hardening
Updated: 2026-10-02

## OWNER DECISIONS

- Web payment gateway = **PARKED**.
- Rental payment flow = **PARKED**.
- Source Sale payment flow = **PARKED**.
- Rental R03 remains **PARKED** on `wip/rental-r03-checkpoint`.
- Existing Rental/Source foundation stays preserved.
- Active Web direction = Auth/Security work that does not depend on payment.
- Development environment rule: inspect first → reuse healthy dedicated DEV resource → provision a safe DEV/test resource if missing; do not push routine DEV credential/bootstrap work to owner.

## WEB-AUTH-01 — VERIFIED

Implemented:

- DB-backed admin login throttle via `admin_login_attempts`: 5 failed attempts / 5 minutes per normalized IP and username, sliding expiry, generic invalid-login response, success resets failed attempts, no raw credential stored.
- PostgreSQL transaction advisory locks serialize the throttle check→record/reset path across workers so concurrent attempts cannot race past the configured threshold.
- Admin self-service active-session API:
  - `GET /api/v1/auth/sessions`
  - `POST /api/v1/auth/sessions/revoke`
  - `POST /api/v1/auth/sessions/revoke-all-others`
- Session ownership enforced server-side; current session is preserved by logout-all-others; revoked/expired sessions are omitted from the active-session list.
- Session response never exposes token/token-hash; user-agent metadata is bounded and control-character sanitized.
- Security audit events for session revoke and logout-all-others contain no password/cookie/token material.
- Admin UI `/admin/sessions` for active sessions and self-service revoke controls.
- Additive/reversible Alembic migration `1a2b3c4d5e6f`.

Verification against current repaired `main` baseline (`834f7fa` at PR integration time):

- GitHub Actions Backend: **1695 passed / 24 skipped / 0 failed** on PostgreSQL 17.
- Real PostgreSQL concurrency race proof runs inside the full suite; threshold+concurrent workers cannot create more than the configured failed-attempt limit.
- Alembic current: `1a2b3c4d5e6f (head)`.
- `alembic check`: **No new upgrade operations detected**.
- Frontend lint/build: **PASS**.
- Deployment configuration validation: **PASS**.
- Earlier analytics/backup/deployment CI failures were baseline defects and were fixed separately on main by `fix(ci): restore cross-platform Web CI baseline` (`834f7fa`).

Not claimed:

- production deploy/migration/verification;
- email-provider auth / verified-email owner login;
- admin invite/activation workflow;
- granular permissions;
- sensitive-action re-auth (`AUTH-010`);
- any payment, DOKU, Midtrans, Rental provisioning/runtime, Source payment, Payment Bot, VPS, or live Telegram action.

## OTHER PROJECT STATE

- Web ↔ Payment local integration: DONE / HOLD.
- Payment Web control + UI01–UI05: DONE LOCAL / HOLD.
- Customer Portal: PROSES; shell/read APIs/Telegram login foundation exists, payment-dependent continuation remains parked.
- Monitoring baseline: DONE LOCAL.
- Backup: automated PostgreSQL backup + restore drill foundation exists; real off-server/cloud provider continuation remains incomplete.
- Rental R02 identity link: DONE LOCAL incl. real PostgreSQL gate; continuation PARKED.
- Source entitlement foundation: DONE LOCAL; continuation PARKED.
- MEDIA → WEB and MENFESS → WEB integration: PARKED until bot domains are ready.
- Production deploy/migration: PARKED unless owner explicitly authorizes it.

## NEXT

After WEB-AUTH-01 merges, continue a non-payment Auth/Security slice. Current canonical next candidate is **AUTH-010 Sensitive-action re-auth**. Start with a small fail-closed contract for selected high-risk OWNER actions; do not imply every platform mutation is protected until explicitly covered and tested.
