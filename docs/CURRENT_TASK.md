# CURRENT TASK

DOMAIN: WEB — AUTH / SECURITY
STATUS: WEB-AUTH-05 PASS ON BRANCH — AUTO-MERGE AUTH FLOW
TASK: Complete server-authoritative ADMIN read permission coverage
Updated: 2026-10-03
Branch: `feat/web-auth-05-complete-admin-read-permissions`
Base main checkpoint: `557acd7`
Validated implementation head: `88b4063f`

## OWNER DECISIONS

- Web payment gateway = **PARKED**.
- Rental payment flow = **PARKED**.
- Source Sale payment flow = **PARKED**.
- Rental R03 remains **PARKED** on `wip/rental-r03-checkpoint`.
- Existing Rental/Source foundation stays preserved.
- Active Web direction = complete Auth/Security code and automated verification before final owner manual verification.
- Every task uses a non-main branch first.
- Standing authorization 2026-10-03: after automated gates PASS, Auth/Security task branches may be fast-forward merged to `main` without per-branch owner approval.
- PR is not required.
- Production deploy/migration, VPS mutation, live provider action, tag/release, force-push/history rewrite, and destructive actions still require explicit owner authorization.
- Manual owner test is deferred until the final Auth checkpoint unless a requirement truly cannot be implemented or validated without an owner decision.

## PASSWORD / CREDENTIAL RULES

### DEV/test credential

- Inspect first; reuse healthy DEV/test resources; provision dedicated safe DEV/test resources when needed.
- Do not repeatedly ask owner to manage routine DEV passwords, database roles, services, or test identities.
- Secret DEV/test values must not be committed, written to docs, or printed in reports/chat.
- Never use production credentials for DEV.

### OWNER password / application re-auth

- OWNER password is secret; never store it in audit logs, source, docs, screenshots, or output.
- Covered sensitive actions verify fresh OWNER password in the backend; an active session alone does not replace re-auth.
- Anti-target-probing flows verify re-auth before target lookup.
- No bypass/default/hardcoded password.

## MERGED AUTH BASELINE

### WEB-AUTH-01

- DB-backed login throttle (`admin_login_attempts`), 5 failures / 5 minutes per normalized IP+username.
- PostgreSQL advisory lock serializes shared-worker throttle mutations.
- Generic invalid-login response; successful login resets failures.
- Active-session list/revoke/logout-all-others API + `/admin/sessions` UI.
- Session ownership and safe metadata enforced.
- Migration `1a2b3c4d5e6f`.

### WEB-AUTH-02 / AUTH-010 PARTIAL

- Fresh OWNER password re-auth for selected ADMIN mutations.
- Re-auth throttle namespace `reauth:*`.
- Anti-target-probing before target lookup on covered flows.
- ADMIN sessions revoked on deactivation.
- `AUTH-010` remains PARTIAL until reusable high-risk mutation coverage is completed.

### WEB-AUTH-03 / AUTH-008 FOUNDATION

- `admin_permissions` DB grants.
- Initial `audit.read` and `bots.read` enforcement.
- OWNER bypass; ADMIN exact live DB grant checks.
- OWNER-only permission mutation with fresh re-auth and audit.
- Migration `2b3c4d5e6f70`.

### WEB-AUTH-04

- Added and enforced `customers.read` for Customer list/detail.
- Existing ADMIN backfill + new ADMIN baseline grant.
- Migration `3c4d5e6f7081`.
- GitHub Actions evidence: backend **1705 passed / 24 skipped / 0 failed**, Alembic head/check PASS, frontend lint/build PASS, deployment PASS.

## PASS — WEB-AUTH-05 / AUTH-008 SERVER COVERAGE

Implemented:

- Expanded granular ADMIN read permissions to the current ADMIN-readable Web control-plane surfaces:
  - `audit.read`
  - `bots.read`
  - `customers.read`
  - `dashboard.read`
  - `analytics.read`
  - `operations.read`
  - `payment.read`
  - `commerce.read`
  - `catalog.read`
  - `bot_definitions.read`
  - `bot_instances.read`
  - `support.read`
  - `transactions.read`
- Legacy `require_admin_or_owner` routes now map centrally to an exact permission and **fail closed** when an ADMIN-readable route has no configured mapping.
- OWNER still bypasses stored grants.
- ADMIN authorization reads current DB grants on every request, so revoke remains immediate without a new session.
- Existing ADMIN accounts are backfilled with the newly introduced read grants so rollout preserves prior access.
- New ADMIN accounts receive the complete baseline read grant set through `BASELINE_ADMIN_PERMISSIONS`.
- Admin Management UI exposes all current read-grant checkboxes using the existing fresh OWNER re-auth flow.
- Added dedicated coverage proving deny-without-grant, wrong-grant denial, exact-grant allow, OWNER bypass, fail-closed unmapped behavior, and enum/baseline parity.
- Historical domain tests that intentionally build partial SQLite schemas use an exact-name compatibility fixture to model migration-backfilled ADMIN state; dedicated permission tests are not monkeypatched.
- Migration `4d5e6f708192` is linear from `3c4d5e6f7081`.

Validation evidence — GitHub Actions run `37053399107`, implementation head `88b4063f`:

- PostgreSQL 17 fresh migration chain through `4d5e6f708192`: PASS.
- Full backend: **1721 passed / 24 skipped / 0 failed**.
- `alembic current`: `4d5e6f708192 (head)`.
- `alembic check`: `No new upgrade operations detected.`
- Frontend lint: PASS.
- Frontend build: PASS.
- Deployment configuration validation: PASS.

`AUTH-008` is not marked fully DONE yet because frontend identity/navigation still knows only role and can show links that backend later denies. Backend authorization is already server-authoritative; the remaining slice is UI/identity parity only.

## NEXT — WEB-AUTH-06

Complete permission-aware authenticated identity and navigation:

- `/auth/me` returns the effective current permission set: OWNER receives the complete baseline permission set; ADMIN receives current DB grants.
- Frontend `AuthUser` carries permissions.
- Admin navigation hides permission-scoped surfaces the current ADMIN cannot read; OWNER remains unaffected.
- Frontend visibility is UX only; backend remains the security authority.
- Add automated backend contract tests and keep frontend lint/build green.
- If PASS, mark `AUTH-008` DONE at code/automated-verification level.

## AUTH WORK STILL OPEN AFTER AUTH-008

- `AUTH-003` production OWNER verified-email + password login.
- `AUTH-004` OWNER email verification.
- `AUTH-005` ADMIN pending/invitation state.
- `AUTH-006` OWNER approval for adding ADMIN.
- `AUTH-007` ADMIN email verification + set password activation.
- `AUTH-010` complete sensitive-action re-auth coverage.
- `AUTH-011` final code/checklist closeout for customer Telegram passwordless identity; live/provider verification remains a final owner/production boundary where applicable.
- Production auth requirement also includes password reset; implement provider-neutral code + automated tests before final owner verification.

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
