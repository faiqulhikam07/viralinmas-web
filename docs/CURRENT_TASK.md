# CURRENT TASK

DOMAIN: WEB — COMMERCE PAYMENT GATEWAY
STATUS: KlikQRIS MY PG sandbox adapter (COM-008/009/010) PROSES — sandbox adapter, webhook, public checkout
TASK: KlikQRIS MY PG sandbox adapter + verified idempotent webhook + public checkout
Updated: 2026-10-04
Branch: `feat/commerce-klikqris-mypg`
Base main checkpoint: `77099e9`

## OWNER DECISIONS

- Web payment gateway = **KLIKQRIS MY PG sandbox** (primary for this task).
- DOKU sandbox retained as fallback/reference until KlikQRIS end-to-end proven.
- Provider-neutral contract preserved; KlikQRIS MY PG uses separate provider code `KLIKQRIS_MYPG_SANDBOX`.
- Production untouched; no real-money payment; no production credential.
- Standing authorization 2026-10-03 for Auth/Security Web does NOT apply to this domain.

## COM-008 KLIKQRIS MY PG ADAPTER

- New `klikqris_mypg_sandbox_adapter.py` with MY PG contract (`/qrisv2/create`, `/qrisv2/status/{merchant_id}/{order_id}`).
- Provider code `KLIKQRIS_MYPG_SANDBOX` (separate from existing `KLIKQRIS_SANDBOX` for regular KlikQRIS).
- `SecretStr` / secret-safe handling; bounded timeout; HTTPS only; sandbox host allowlist; no credential logging.
- Canonical statuses: PENDING, PAID, EXPIRED; unknown fails closed.
- `total_amount` stored as `payable_amount`; requested amount preserved separately.
- Status URL builder fixed: includes `merchant_id` in path per MY PG contract, with path-safe URL encoding.

## COM-009 KLIKQRIS VERIFIED IDEMPOTENT WEBHOOK

- New `klikqris_mypg_notification.py` for MY PG webhook signature verification.
- Webhook route `POST /api/v1/commerce/webhooks/klikqris-mypg`.
- Signature verified against stored transaction signature from create response (persisted in `provider_payload`).
- No static webhook secret — callback signature compared with CREATE response signature via constant-time comparison.
- Official MY PG payload contract: top-level `status`/`message`/`data`, data contains `order_id`, `amount_request`, `amount_paid`, `payment_date`, `status`, `merchant_id`, `via`, `signature`.
- Amount contract: `amount_request` must match server-side payment amount; `amount_paid` must match persisted provider payable_amount.
- Deterministic idempotency event ID from hash of provider_code + order_id + status + payment_date + signature.
- Idempotent: duplicate webhook acknowledged without mutation.
- Fail closed: invalid signature, wrong order, wrong amount, unknown status, wrong provider all rejected.

## COM-010 PUBLIC CHECKOUT KLIKQRIS

- Generalized public checkout service/API for provider-neutral contract.
- Server selects provider from config/allowlist; browser cannot select provider arbitrarily.
- Checkout response includes `payable_amount`, `checkout_url`, `qr_payload`.
- DOKU implementation retained but not primary for this task.

## CONTRACT AUDIT (GPT Technical Lead, post-checkpoint 53e6ad6)

Three contract issues found and fixed:

1. **Status URL bug**: `check_status()` only appended `order_id` to `/qrisv2/status/`. Fixed to include `merchant_id` per MY PG contract: `/qrisv2/status/{merchant_id}/{order_id}`. Path segments are URL-encoded for safety.

2. **Webhook payload mismatch**: Parser expected `order`/`transaction` structure. Refactored to official MY PG payload: top-level `status`/`message`/`data`, data contains `order_id`, `amount_request`, `amount_paid`, `payment_date`, `status`, `merchant_id`, `via`, `signature`.

3. **Fake webhook_secret**: `klikqris_mypg_webhook_secret` had no contract evidence. Removed from settings, notification config, tests, and docs. Signature verified against CREATE response signature (constant-time comparison).

Additional fixes:
- **Amount contract**: `amount_request` must match server-side payment amount; `amount_paid` must match persisted provider payable_amount.
- **Event idempotency**: Deterministic event ID from hash of provider_code + order_id + status + payment_date + signature (not raw signature).
- **Signature not exposed**: No signature in public checkout/admin API responses.
- **payable_amount DTO gap**: `ProviderPaymentResult` lacked `payable_amount` field, causing `commerce_payment_service.prepare_payment()` to always persist `None` for KlikQRIS payable amount. Fixed: added `payable_amount: int | None = None` to `ProviderPaymentResult`, propagated from `KlikQRISMyPGSandboxAdapter.request_payment()`, and replaced `getattr` with direct field access in `commerce_payment_service`. End-to-end regression test added.

## SANDBOX STATUS

- Code + automated contract verification: PASS
- Real KlikQRIS sandbox CREATE -> SUCCESS -> webhook -> PAID: UNVERIFIED (waiting for credential)
- Sandbox endpoint `/qrisv2/create` verified via official simulator
- Sandbox status URL NOT VERIFIED (public docs unclear); isolated contract for easy correction

## WORK CLOUD CHECKPOINT EVIDENCE (2026-10-04)

GitHub source at task start was `8182e7bec04f45eec8e4c7c9031a54528f22630d`,
one commit newer than the supplied `ec7ab6a` checkpoint. Its `payable_amount`
fix was already present: provider-neutral DTO default `None`, real MY PG
adapter propagation, and direct field access in `prepare_payment()`.
DOKU remains compatible through the default `None`.

Cloud validation commit: `6d0dc89309e5077209717fbc4ca1ce1a936d5901`.
[GitHub Actions run 37224387045](https://github.com/faiqulhikam07/viralinmas-web/actions/runs/37224387045)
completed **SUCCESS**. Environment: `ubuntu-latest`, Python 3.12,
PostgreSQL **17.11 (Debian 17.11-1.pgdg13+2)** via disposable `postgres:17`
CI service. No production database/credential or VPS was accessed.

- Focused Commerce/provider suite: **216 passed / 0 failed**, both in Work
  and CI (MY PG adapter + notification + webhook, public checkout,
  payment/order services and DOKU regressions).
- Separate Work runs: **65 KlikQRIS passed**; **103 DOKU passed**
  (adapter + webhook regression).
- New actual-layer regression: real `KlikQRISMyPGSandboxAdapter` with fake
  transport -> public checkout -> `request_payment()` -> provider DTO ->
  `prepare_payment()` -> persisted payment. Requested amount **30000**,
  payable amount **30021**, equal payment/provider references, internal
  CREATE signature persisted, initial status **PENDING**.
- The same regression exercises the real HTTP webhook route: wrong
  `amount_request`, wrong `amount_paid`, and wrong signature are rejected
  without payment/order/event mutation; matching SUCCESS makes payment and
  order **PAID**; duplicate event is idempotent. Public create/status/replay
  responses retain the payable amount and expose no provider payload,
  signature, or API key. No real provider request was sent.
- Full backend CI: **1975 passed / 26 skipped / 0 failed**. Work with SQLite:
  **1974 passed / 27 skipped / 0 failed**. Opt-in suites remain skipped in
  the default run; the new PostgreSQL migration test runs separately below.
- Initial Work full run had 3 failures due to missing `socksio` required by
  the Work SOCKS proxy environment. Installing it only in the disposable
  test environment produced **3/3 passing focused reruns** and the full
  passing rerun above. Repository requirements/source were not changed.
- Frontend Work and CI: `tsc --noEmit`, `npm run lint`, and `npm run build`
  **PASS**. Work `compileall` and `git diff --check`: **PASS**.

### Real PostgreSQL migration proof

`tests/test_klikqris_mypg_migration_postgres.py`: **1 passed / 0 skipped**
in the explicit CI migration step. It creates a separate random
`klikqris_migration_test_*` database on the guarded loopback test server;
it never resets/downgrades the configured CI database. The generated
database was removed after successful verification.

1. Real upgrade on the empty disposable database to **7a8b9c0d1e2f**:
   revision verified, the three new columns absent.
2. Upgrade **7a8b9c0d1e2f -> b2c3d4e5f6a7**: `qr_payload` varchar(2048),
   `payable_amount` bigint, and `provider_payload` JSON present; all nullable
   with no column default.
3. `alembic current`: **b2c3d4e5f6a7 (head)**.
   `alembic check`: **No new upgrade operations detected.**
4. Downgrade exactly **b2c3d4e5f6a7 -> 7a8b9c0d1e2f**: revision verified,
   all three columns absent. **No downgrade base.**
5. Re-upgrade `head`: all three columns restored, revision verified;
   `alembic current` and `alembic check` returned the same clean results.

The ordinary CI database also passed upgrade head/current/check after the
full backend suite. Migration `revision`, `down_revision`, and docstring
`Revises:` match **b2c3d4e5f6a7 / 7a8b9c0d1e2f**.

COM-008 / COM-009 / COM-010 remain **PROSES**. Real provider sandbox
CREATE -> simulator SUCCESS -> webhook -> PAID remains **UNVERIFIED**;
authorized sandbox credentials were not available to this Work task.
No merge to main, deployment, real-money payment, or production mutation.

## PASSWORD / CREDENTIAL RULES

- Inspect/reuse/provision safe DEV/test resources without repeatedly asking owner for routine credentials.
- Never commit or print secret values; never use production credentials for DEV.
- OWNER password is secret and is never stored in source/docs/audit/output.
- Covered sensitive actions require fresh backend OWNER-password verification; an authenticated session alone is insufficient.
- Anti-target-probing flows verify re-auth before target lookup.
- No bypass/default/hardcoded password.

## FINAL AUTH STATUS (AUDITED AGAINST MERGED EVIDENCE)

| Item | Status | Evidence |
|---|---|---|
| AUTH-001 DEV owner credential | DONE | `.env.example` + `scripts/seed_dev_owner.py`, no secret in repo |
| AUTH-002 DEV seed refuses production | DONE | safety baseline |
| AUTH-003 Production OWNER verified email + password | DONE (code + automated verification) | `login_admin` enforces verified-email OWNER login when `AUTH_OWNER_EMAIL_LOGIN_ENFORCED=true`; `tests/test_admin_owner_email_auth.py::test_owner_email_login_enforcement_is_fail_closed_after_rollout_flag` |
| AUTH-004 OWNER email verification | DONE | single-use hashed token + audit in `admin_identity_service.request_owner_email_verification` / `verify_owner_email`; `POST /auth/owner-email/request-verification`, `POST /auth/owner-email/verify` |
| AUTH-005 ADMIN pending/invitation state | DONE | `admin_users.admin_status` PENDING/INVITED/ACTIVE (migration `6f708192a3b4`); invite creates inactive PENDING ADMIN with zero grants |
| AUTH-006 OWNER approval ADMIN | DONE | `invite_admin` -> owner e-mail approval link -> `approve_admin_invitation` (PENDING -> INVITED); OWNER-only + fresh re-auth + audited |
| AUTH-007 ADMIN verify email + set password | DONE | `activate_invited_admin` (INVITED -> ACTIVE, email verified, baseline grants); invitation token cannot be reused as a reset token |
| AUTH-008 granular ADMIN permissions | DONE | `admin_permissions` exact grants, OWNER bypass, central fail-closed mapping for legacy ADMIN read routes, effective permissions on login and `/auth/me`, immediate revoke |
| AUTH-009 login rate limiting | DONE | DB-backed `admin_login_attempts`, 5 failures / 5 min per normalized IP+identifier, advisory-lock serialization, generic response, success resets |
| AUTH-010 sensitive-action fresh re-auth | DONE | shared guard `require_fresh_owner_password()` on **61** high-risk control-plane mutations, verified before target lookup, generic 403, `reauth:*` throttle, password never persisted/logged/audited and never reaches a domain service |
| AUTH-011 customer Telegram passwordless identity | DONE | opaque hashed challenge, server-verified HMAC proof, replay store, single-use exchange, server-authoritative binding, HttpOnly/SameSite/Secure session, unauthenticated budgets |

Provider-neutral password reset (part of the AUTH-003/004 contract) is implemented,
tested, and audited: request is non-enumerating, token is single-use, completion
revokes every active session of that admin.

### AUTH-010 coverage boundary (locked)

- **61** guarded endpoints, all listed in `backend/tests/test_sensitive_reauth_coverage.py::COVERED_MUTATIONS`.
- That matrix is now **verified against the running app**: `test_covered_matrix_matches_every_guarded_route`
  walks the real router tree, finds every handler that calls the shared guard, and
  fails if the two sets diverge in either direction or if the count changes. A guarded
  endpoint can no longer be added without a matching automated contract case.
- Every covered endpoint that has a Web UI surface now prompts `Password OWNER saat ini`,
  disables the action while the field is empty, and clears the field after each attempt
  (success or failure). Covered UI surfaces: 25 admin pages.
- `operations` write API stays OWNER-only + audited and is an intentional
  non-candidate: the same service layer backs non-interactive automation
  (`scripts/run_operations_checks.py`, Monitor Bot `/ack`). Provider webhooks, customer
  portal auth flows, and self-service logout/session revoke are also intentional
  non-candidates.

### AUTH-010 gap closed in this final slice

Two real defects were found and fixed:

1. **Covered payment admin surfaces could not be used.** The backend has required
   `owner_password` since WEB-AUTH-02/09, but the Web UI for payment talents, promos,
   channels, packages, VS config, broadcast templates, and support tickets never sent
   it, so those forms failed closed with `422`/`403`. The frontend API client and all
   caller pages now send the proof, prompt for it, disable the action while empty, and
   clear it afterwards. `createPaymentTalent` was also still missing the field.
2. **`POST /payment/talents` (create) was guarded but had no automated contract case.**
   Added to `COVERED_MUTATIONS`; the matrix-sync test above would have caught it.

## FINAL CHECKPOINT EVIDENCE

Environment: local PostgreSQL 18.6 on loopback 5432, disposable DEV/test database
`viralinmas_test` with CI-parity role, reused (not re-created). Production untouched.

- Targeted Auth suites: **261 passed**.
- Full backend: **1907 passed / 25 skipped / 0 failed** (CI parity:
  `APP_ENV=test`, `DATABASE_URL` pointing at the disposable database, no opt-in flags).
- AUTH-011 PostgreSQL concurrency module (opt-in): **4 passed** — concurrent exchange
  yields exactly one session, one canonical event row, one identity binding, and one
  admitted caller per budget unit.
- `alembic current`: `7a8b9c0d1e2f (head)`.
- `alembic check`: **No new upgrade operations detected.**
- Migration proof for the new revision: fresh empty-database upgrade `base -> head`
  PASS, `downgrade 6f708192a3b4` recreates the constraint PASS, re-`upgrade head` PASS,
  and `token_hash` uniqueness is still enforced after the constraint is dropped
  (duplicate insert rejected by `ix_admin_auth_tokens_token_hash`).
- Frontend `tsc --noEmit`: PASS. `npm run lint`: PASS. `npm run build`: PASS (53 routes).
- Deployment configuration: shell syntax + executability + pm2 config validation PASS;
  deployment contract tests PASS. The POSIX `chmod 600` env-permission assertions cannot
  be executed on Windows/MSYS and remain covered by CI on `ubuntu-latest`.

## Known non-Auth finding (not fixed, out of scope)

`alembic downgrade base` leaves four PostgreSQL ENUM types behind
(`payment_channel_purpose`, `telegram_channel_access_type`, `payment_channel_status`,
`broadcast_media_type`) because their downgrade functions do not drop them, so a
`downgrade base` -> `upgrade head` cycle fails on `CREATE TYPE ... already exists`.
This is pre-existing, unrelated to Auth, and only affects full rollback to the very
first revision. Recorded in the Master Checklist as a Payment/ops follow-up.

## MANUAL OWNER VERIFICATION HANDED OVER AT THIS CHECKPOINT

Only three items cannot be proven by the repository's automated/offline tooling:

1. **Real auth e-mail delivery.** Verification, invitation, and password-reset mails were
   exercised through a fake provider inside the test suite only. A real mailbox delivery
   in an operator environment is still unverified. No live provider action was performed.
2. **Production rollout of verified-email OWNER login.** `AUTH_OWNER_EMAIL_LOGIN_ENFORCED`
   is a deliberate operator flag, default `false`, so an existing production OWNER can
   attach and verify an email before enforcement is switched on. Turning it on and logging
   in with the verified email requires the production environment, which stays untouched.
3. **Browser confirmation of the OWNER-password prompts** on the payment admin surfaces
   converted in this slice — broadcast templates, channels, package management, promos,
   talents, and VS config. The repository has no frontend test runner, so these pages are
   only covered by `tsc`, ESLint, and the production build.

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
