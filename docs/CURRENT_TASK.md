# CURRENT TASK

DOMAIN: WEB — AUTH / SECURITY
STATUS: WEB-AUTH-09 PASS ON BRANCH — SENSITIVE-ACTION RE-AUTH COVERAGE
TASK: Complete reusable high-risk sensitive-action fresh OWNER re-auth coverage
Updated: 2026-10-03
Branch: `feat/web-auth-09-sensitive-reauth-coverage`
Base main checkpoint: `1587150`
Validated implementation head: `1587150` + uncommitted WEB-AUTH-09 work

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

### WEB-AUTH-02 / AUTH-010 FOUNDATION

- Fresh OWNER password re-auth for selected ADMIN mutations.
- Re-auth throttle namespace `reauth:*`.
- Anti-target-probing before target lookup on covered flows.
- ADMIN sessions revoked on deactivation.

## PASS — WEB-AUTH-09 / AUTH-010 COVERAGE (AUTH-010 COMPLETE)

Reusable fresh OWNER re-auth now covers **60 high-risk Web control-plane mutations** (44 prior + 14 catalog manage + 2 commerce order transitions), enforced by the single shared guard `require_fresh_owner_password()` in `backend/app/auth/reauth.py`.

Operations audit outcome (intentional non-candidate, documented): the `operations` write API (`POST /operations/health/components`, `/operations/alerts`, `/operations/alerts/{id}/ack|resolve`, `/operations/incidents`, `/operations/incidents/{id}/ack|resolve`) is OWNER-only and audited today, but is also reachable via non-interactive paths — the scheduled collector `scripts/run_operations_checks.py` writes health/alert state through the same service layer, and the Monitor Bot acknowledge path (`monitor_bot_service._cmd_ack`) drives `acknowledge_alert`/`acknowledge_incident` without an interactive OWNER password. Adding an interactive fresh-password requirement on those HTTP endpoints would break monitoring/automation parity without adding a distinct interactive control-plane risk. `operations` therefore stays OWNER-only + audited, with no fresh re-auth, by explicit owner-classified decision. Provider webhooks, customer portal auth flows, and self-service logout/session revoke remain intentional non-candidates as before.

Contract, identical on every covered endpoint and fail-closed:

- an authenticated session alone never reaches the mutation;
- the proof is verified as the first statement of the endpoint body, **before any target lookup**, so a missing or wrong proof cannot be used to discover whether the target exists;
- missing proof → `422` naming `owner_password`; wrong proof → generic `403 "Konfirmasi password OWNER gagal."`, identical for existing and missing targets;
- the existing `reauth:*` DB-backed throttle still applies, and a correct proof is refused once throttled;
- the submitted password is never persisted, logged, or audited, and never reaches a domain service.

Implementation notes:

- HTTP request schemas are now separated from domain-service payload schemas (`…Request` adds `owner_password`; the service receives the pure payload via `service_payload()`). This matches the pattern already used by bots, bot definitions, and bot instances.
- This separation closed a real secret-leak bug: `update_package` applies `model_dump()` field-by-field with `setattr`, so the OWNER password would previously have been written onto the ORM row and into the audit `changed_fields`.
- Frontend: every covered admin surface now prompts `Password OWNER saat ini`, disables its action while empty, and clears the field after the attempt completes (success or failure). Thirteen pages now covered — the prior nine (bot blocklist, bots, bot instances, bot instance detail, payment manual claims, payment manual claim detail, payment manual sales, payment transaction detail) plus products, product detail, plans, and order detail for this AUTH-010 closeout.

Covered surfaces (60): all 44 prior surfaces, plus catalog manage product create/update/lifecycle; plan create/update/lifecycle; capability create/update/lifecycle; plan-capability assign/update; offer create/update/lifecycle; plus commerce order submit and cancel. All follow the same Request/service_payload split: `owner_password` lives only on the `*Request` HTTP schema, is verified first via the shared guard before any target lookup, and never reaches the domain service, ORM row, or audit payload.

Validation evidence (AUTH-010 closeout):

- Full backend: **1864 passed / 25 skipped / 0 failed** (single fixed-order run on this branch).
- Frontend `tsc --noEmit`: PASS. Frontend lint: PASS. Frontend build: PASS.
- `alembic current`: `6f708192a3b4 (head)` on disposable DEV DB `viralinmas_test` (existing local PostgreSQL service reused, disposable role+DB created with CI-parity credentials; production untouched).
- `alembic check`: **FAIL (pre-existing drift, not from AUTH-010)** — `New upgrade operations detected: [('remove_constraint', UniqueConstraint(token_hash on admin_auth_tokens))]`. Migration `5e6f708192a3` creates both a `UniqueConstraint("token_hash")` and a unique index `ix_admin_auth_tokens_token_hash` on the same column, while the model declares only the unique index. Reproduced on the clean tree via stash, so no AUTH-010 file introduced it. Fix belongs to a dedicated migration-alignment slice, not to this auth slice; no migration was modified here.

Pre-existing defects found and fixed while closing this slice (none introduced by WEB-AUTH-09):

- `backend/tests/test_backup_service.py`, `backend/tests/test_operations_service.py`, and `backend/tests/test_operational_monitoring_service.py` each built their SQLite schema from the **global** SQLAlchemy `Base.metadata` and then removed every table they did not need. That permanently destroyed the production model registry for the rest of the pytest session, so any later suite deriving its schema from `Base.metadata` failed with `no such table: admin_login_attempts` — which is why `test_sensitive_reauth_coverage.py` passed alone (94 passed) but produced 500s in the full suite. Each now copies into a fresh `MetaData()`.

`AUTH-010` closeout decision (owner-classified, implemented in this slice):

- `catalog_manage` — CONVERTED (all 14 OWNER mutations listed above).
- `commerce_orders` — CONVERTED submit/cancel only; create/list/detail and the wider commerce/payment lifecycle are unchanged per task boundary.
- `operations` — INTENTIONAL NON-CANDIDATE: OWNER-only + audited write API stays as-is because the same service layer backs non-interactive automation (`scripts/run_operations_checks.py` collectors, Monitor Bot `/ack` paths); an interactive fresh-password requirement would break monitoring/automation parity.
- Intentionally **not** re-auth candidates (unchanged): provider webhooks (`commerce_webhooks`), customer portal auth flows, and self-service session logout/revoke.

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

1. `WEB-AUTH-10`: final code/security/checklist closeout for customer Telegram passwordless identity (`AUTH-011`), with live provider verification deferred to final owner boundary.
2. Optional `AUTH-010` extension: classify `catalog_manage`, `operations`, and `commerce_orders` mutations as in-scope or out-of-scope for fresh re-auth, then convert the ones agreed to be high-risk.
3. Final Auth checkpoint: synchronize permanent docs/checklist, remove temporary `docs/TASK.md`, run final automated gates, then give owner one consolidated manual verification list.

Already merged and closed: `WEB-AUTH-01`, `WEB-AUTH-02`, `WEB-AUTH-03`, `WEB-AUTH-04`, `WEB-AUTH-05`, `WEB-AUTH-06`, `WEB-AUTH-07`, `WEB-AUTH-08`.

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
