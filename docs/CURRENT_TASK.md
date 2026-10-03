# CURRENT TASK

DOMAIN: WEB — AUTH / SECURITY
STATUS: WEB-AUTH-06 PASS ON BRANCH — AUTO-MERGE AUTH FLOW
TASK: Complete permission-aware authenticated identity/navigation
Updated: 2026-10-03
Branch: `feat/web-auth-06-permission-aware-identity-nav`
Base main checkpoint: `64ff43a`
Validated implementation head: `46013f9`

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

- Inspect/reuse/provision safe DEV/test resources without repeatedly asking owner for routine credentials.
- Never commit or print secret values; never use production credentials for DEV.
- OWNER password is secret and is never stored in source/docs/audit/output.
- Covered sensitive actions require fresh backend OWNER-password verification; an authenticated session alone is insufficient.
- Anti-target-probing flows verify re-auth before target lookup.
- No bypass/default/hardcoded password.

## MERGED AUTH BASELINE

### WEB-AUTH-01

- DB-backed login throttle (`admin_login_attempts`), 5 failures / 5 minutes per normalized IP and username.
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
- `AUTH-010` remains PARTIAL until high-risk mutation coverage is completed.

### WEB-AUTH-03..05 / AUTH-008 BACKEND

- `admin_permissions` stores live exact grants; OWNER bypasses grants.
- Current read permissions cover Audit, Bots, Customers, Dashboard, Analytics, Operations, Payment, Commerce, Catalog, Bot Definitions, Bot Instances, Support, and Transactions.
- Legacy ADMIN-readable routes map centrally to an exact permission and fail closed when unmapped.
- Existing ADMINs are migration-backfilled; new ADMINs receive the baseline read set.
- Permission mutation remains OWNER-only, fresh-re-authenticated, and audited.
- Latest permission migration: `4d5e6f708192`.
- WEB-AUTH-05 CI evidence: backend **1721 passed / 24 skipped / 0 failed**, Alembic current/check PASS, frontend lint/build PASS, deployment PASS.

## PASS — WEB-AUTH-06 / AUTH-008 COMPLETE

Implemented:

- Authenticated identity now exposes server-computed current effective permissions on both login response and `GET /api/v1/auth/me`.
- OWNER identity receives the complete baseline permission set without stored grants.
- ADMIN identity receives only current DB grants; revoked grants disappear on the next identity fetch without issuing a new session.
- Frontend `AuthUser` has the same typed permission vocabulary as the backend contract.
- Admin navigation hides permission-scoped links for ADMIN accounts without the exact read grant.
- OWNER navigation remains unrestricted for permission-scoped links.
- Existing OWNER-only Telegram Actions, Bot Blocklist, talent, and sensitive configuration surfaces remain OWNER-only instead of being weakened to a read grant.
- Session Security remains visible to authenticated users because it is self-service session management.
- Navigation filtering is UX parity only; backend authorization remains the security authority.
- Added backend contract coverage for OWNER effective permissions, ADMIN exact grants, and immediate revoke behavior.
- Historical partial SQLite session tests now include the `admin_permissions` table without changing their original behavioral assertions.

Validation evidence — GitHub Actions run `37094049334`, implementation head `46013f9`:

- Full backend: **1723 passed / 24 skipped / 0 failed**.
- `alembic current`: `4d5e6f708192 (head)`.
- `alembic check`: `No new upgrade operations detected.`
- Frontend lint: PASS.
- Frontend build: PASS.
- Deployment configuration validation: PASS.

Result: `AUTH-008` is **DONE at code + automated-verification level**. Backend remains authoritative and frontend identity/navigation now matches the permission contract.

## NEXT AUTH SLICES

1. `WEB-AUTH-07`: production OWNER verified-email + password identity, OWNER email verification, and provider-neutral password-reset foundation (`AUTH-003`, `AUTH-004`).
2. `WEB-AUTH-08`: ADMIN PENDING → owner approval → invitation → verify email → set password → ACTIVE (`AUTH-005`, `AUTH-006`, `AUTH-007`).
3. `WEB-AUTH-09`: finish reusable high-risk sensitive-action fresh re-auth coverage (`AUTH-010`).
4. `WEB-AUTH-10`: final code/security/checklist closeout for customer Telegram passwordless identity (`AUTH-011`), with live provider verification deferred to final owner boundary.
5. Final Auth checkpoint: synchronize permanent docs/checklist, remove temporary `docs/TASK.md`, run final automated gates, then give owner one consolidated manual verification list.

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
