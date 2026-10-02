# CURRENT TASK

DOMAIN: WEB — AUTH / SECURITY
STATUS: WEB-AUTH-04 PASS ON BRANCH — READY FOR OWNER MERGE
TASK: Extend AUTH-008 with `customers.read`
Updated: 2026-10-03
Branch: `feat/web-auth-04-customers-read-permission`
Base main checkpoint: `0a29b42`
Validated implementation head: `63229dc1`

## OWNER DECISIONS

- Web payment gateway = **PARKED**.
- Rental payment flow = **PARKED**.
- Source Sale payment flow = **PARKED**.
- Rental R03 remains **PARKED** on `wip/rental-r03-checkpoint`.
- Existing Rental/Source foundation stays preserved.
- Active Web direction = Auth/Security work that does not depend on payment.
- Git workflow = **branch task → CI/test → owner approve → merge main**; PR tidak wajib.
- GPT Chat/agent may work and push on a non-main task branch in approved scope; `main`, tag/release, production, deploy, and destructive actions still require explicit owner approval.
- Development environment rule: inspect first → reuse healthy dedicated DEV resource → provision safe DEV/test resource if missing; routine password/database/service bootstrap should not be pushed back to owner when the executor can handle it safely.

## PASSWORD / CREDENTIAL RULES

### DEV/test credential

- Do not repeatedly ask owner to create/manage DEV passwords, database roles, services, or test identities for routine development.
- Reuse a healthy DEV resource; if missing, create a dedicated DEV/test resource safely.
- Secret DEV/test values must not be committed, written to docs, or printed in reports/chat.
- Never use production credentials for DEV.
- For PostgreSQL tests, prefer a disposable database on the existing DEV PostgreSQL server; never destructively touch `viralinmas_dev`.

### OWNER password for application re-auth

- OWNER password is secret; never store it in audit logs, source, docs, or output.
- Covered sensitive actions must verify a fresh OWNER password in the backend; an active session alone does not replace re-auth.
- Where anti-target-probing applies, re-auth happens before target lookup.
- UI clears the OWNER password field after the covered mutation flow.
- No bypass/default/hardcoded password.
- Do not claim platform-wide re-auth coverage beyond explicitly implemented and tested surfaces.

## MERGED BASELINE

### WEB-AUTH-01

- DB-backed login throttle (`admin_login_attempts`), 5 failures / 5 minutes per normalized IP and username.
- PostgreSQL transaction advisory lock protects the throttle race across workers.
- Generic invalid-login response; successful login resets failed attempts; no raw credential stored.
- Admin active-session list/revoke/logout-all-others API + `/admin/sessions` UI.
- Session ownership enforced; safe metadata only; revoke actions audited.
- Migration `1a2b3c4d5e6f`.

### WEB-AUTH-02 / AUTH-010 PARTIAL

- Fresh OWNER password re-auth for selected ADMIN mutations.
- Re-auth throttle namespace `reauth:*`.
- Anti-target-probing before target lookup on covered flows.
- ADMIN sessions revoked when ADMIN is deactivated.
- OWNER password is not stored in audit events.
- `AUTH-010` remains **PARTIAL/PROSES** platform-wide.

### WEB-AUTH-03 / AUTH-008 PARTIAL BASELINE

- `admin_permissions` model/table with unique `(admin_user_id, permission)` grants.
- Pilot grants `audit.read` and `bots.read`.
- OWNER bypasses grants as superuser; ADMIN requires the exact current DB grant on every request.
- Audit Log and Bot Registry read surfaces are permission-gated.
- Existing ADMIN accounts were backfilled to preserve prior read access; new ADMIN accounts receive baseline grants.
- Permission mutation is OWNER-only, fresh-re-authenticated before target lookup, and audited without password material.
- Admin Management UI exposes grant checkboxes.
- Migration `2b3c4d5e6f70`.
- Pre-merge validation evidence: backend **1704 passed / 24 skipped / 0 failed**, Alembic current/check PASS, frontend lint/build PASS, deployment configuration PASS.
- `AUTH-008` remains **PARTIAL/PROSES**, not platform-wide complete.

## PASS ON BRANCH — WEB-AUTH-04 / AUTH-008 CUSTOMER READ SLICE

Implemented:

- Added exact permission `customers.read`.
- `GET /api/v1/customers` and `GET /api/v1/customers/{customer_id}` now require `customers.read` for ADMIN.
- OWNER remains superuser/bypass and does not need a stored grant.
- Existing ADMIN accounts receive `customers.read` through additive migration backfill so rollout preserves prior read access.
- New ADMIN accounts receive `customers.read` through `BASELINE_ADMIN_PERMISSIONS`.
- Admin Management UI exposes `Baca Customer` using the existing fresh OWNER re-auth permission-update flow.
- Regression coverage proves ADMIN denied without the grant and allowed with the grant; OWNER and anonymous boundaries remain intact.
- Migration `3c4d5e6f7081` is linear from `2b3c4d5e6f70`; downgrade removes only `customers.read` rows.

Validation evidence — GitHub Actions CI run 162 on implementation head `63229dc1`:

- Backend PostgreSQL 17: **1705 passed / 24 skipped / 0 failed**.
- Fresh migration chain applied through `3c4d5e6f7081` successfully.
- `alembic current`: `3c4d5e6f7081 (head)`.
- `alembic check`: `No new upgrade operations detected.`
- Frontend lint: **PASS**.
- Frontend build: **PASS**.
- Deployment configuration validation: **PASS**.

Meaning of `AUTH-008`: still **PARTIAL/PROSES**. Granular permission coverage now includes Audit Log, Bot Registry reads, and Customer reads, but this is not platform-wide permission coverage.

Not claimed:

- customer mutation permissions;
- conversion of all ADMIN-accessible endpoints;
- production migration/deploy/verification;
- payment, Rental runtime/payment, Source payment, Payment Bot, VPS, or live Telegram/provider action.

## NEXT

1. Owner approval is required before fast-forwarding WEB-AUTH-04 into `main`.
2. After merge, start any next Auth/Security slice from fresh `main` on a new branch.
3. If continuing AUTH-008, convert only one additional coherent ADMIN-accessible surface group at a time; do not broad-rewrite all permissions.

## OTHER PROJECT STATE

- Web ↔ Payment local integration: DONE / HOLD.
- Payment Web control + UI01–UI05: DONE LOCAL / HOLD.
- Customer Portal: PROSES; payment-dependent continuation remains PARKED.
- Monitoring baseline: DONE LOCAL.
- Backup foundation + restore drill exists; real off-server/cloud provider continuation incomplete.
- Rental R02 identity link: DONE LOCAL; continuation PARKED.
- Source entitlement foundation: DONE LOCAL; continuation PARKED.
- MEDIA → WEB and MENFESS → WEB integration: PARKED until bot domains are ready.
- Production deploy/migration: PARKED unless owner explicitly authorizes it.
