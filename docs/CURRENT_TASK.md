# CURRENT TASK

DOMAIN: WEB — AUTH / SECURITY
STATUS: WEB-AUTH-01 DONE LOCAL (auth hardening slice)
TASK: WEB-AUTH-01 — Admin Auth Security Hardening
Updated: 2026-10-01
Baseline: `main @ 152657d`, clean working tree at start (verified `git status --short` empty, branch `main`, HEAD `152657d`).

## OWNER DECISIONS (latest, must be respected)

- Web payment gateway = **PARKED** (jangan sentuh DOKU).
- Rental payment flow = **PARKED**.
- Source Sale payment flow = **PARKED**.
- Rental R03 branch tetap **PARKED** (`wip/rental-r03-checkpoint`).
- Jangan sentuh DOKU, Midtrans, Rental provisioning, Source payment, atau Payment Bot.
- Existing Rental/Source foundation **dipertahankan**, bukan dihapus.
- **Active Web work = Auth/Security** (this task).

## DONE LOCAL — WEB-AUTH-01 Admin Auth Security Hardening

Meaning: server-authoritative hardening of admin/owner authentication and
session management, without email provider and without production action.
Only additive/reversible schema change (single Alembic head `1a2b3c4d5e6f`).

Implemented:

1. **Login abuse protection (AUTH-009)** — DB-backed authoritative rate limiting
   replacing the prior Python in-memory-only limiter. New `admin_login_attempts`
   table records failed/successful attempts per normalized identifier (IP +
   username). Deterministic limits (5 failed / 5 min / identifier, configurable
   constants), no permanent account lockout (sliding window auto-expires), no raw
   credential stored, and failed login still returns the same generic
   "Username atau password salah." for both unknown-user and wrong-password.
   Successful login clears failed attempts and records a success row.
   Multi-worker/process correct because the state is DB-backed (shared across
   workers), not Python in-memory.

2. **Admin session management** — reuses the existing `AdminSession` model.
   New endpoints under `/api/v1/auth/sessions`:
   - `GET /sessions` — list current admin's own sessions (safe metadata only:
     created/expires/revoked/last_seen, IP, sanitized user-agent), flags the
     current session, and exposes `current_session_id`.
   - `POST /sessions/revoke` — revoke a specific session, ownership-enforced
     (must belong to the current admin).
   - `POST /sessions/revoke-all-others` — revoke all other sessions, always
     keeping the current session.
   API never exposes a session token or token hash; only safe metadata. OWNER
   has no endpoint that reads another admin's raw session token.

3. **Audit** — security-relevant actions are audited via the existing
   `AuditLog`: `auth.session_revoke` and `auth.logout_all_others`. No password,
   cookie, or raw token/hash is ever written to audit rows.

4. **Frontend** — smallest coherent security UI at `/admin/sessions` (linked in
   the sidebar "Konfigurasi" section): lists active sessions, flags the current
   session, allows revoking an owned session, and "Logout Semua Perangkat Lain"
   (which preserves the current session).

5. **Database** — reused existing `AdminSession` schema; added a single additive
   and reversible migration `1a2b3c4d5e6f` creating `admin_login_attempts`
   (Integer/String/DateTime/Boolean only, PostgreSQL + SQLite portable) with
   indexes on `identifier` and `attempt_at`. Single Alembic head. No production
   migration.

### VERIFICATION (local only, no production)

- Targeted auth tests PASS: `test_auth_rate_limit.py` (7) + `test_auth_sessions.py`
  (7) = **14 passed**. Covers rate-limit under/at/expiry/clear/normalize/separate
  identifiers/success-reset; session list/current/revoke/revoke-all-others;
  ownership boundary across admins; unauthorized denial; token/hash
  non-exposure; audit rows contain no secret material.
- Regression subset PASS: cookie security + CSRF (11), root/backup/bot-registry
  API (14). Full backend **1691 passed / 24 skipped / 3 failed** — the 3 failures
  are `test_analytics_retention_timezone.py` (`KeyError: '2026-10'`, a
  date/environment bucket issue) **unrelated to auth** (no changed file touches
  analytics; verified via `git status`).
- Concurrency proof (DB-backed throttle across workers): 4 independent workers
  (separate engines/sessions) wrote 8 shared failed rows; fresh DB-backed
  connection observed the rate limit — state is DB-shared, not in-memory. PASS.
- Migration DDL verified portable & reversible (upgrade creates table+indexes,
  rows insert, downgrade drops cleanly). `alembic heads` = single head
  `1a2b3c4d5e6f`.
- Frontend: **tsc PASS, lint PASS, build PASS** (`/admin/sessions` route built).

NOT done / out of scope (must not be implied):
- Email provider auth, admin invite/approval (AUTH-005/006/007), granular
  permissions (AUTH-008), sensitive-action re-auth (AUTH-010).
- Production login via verified email (AUTH-003/004).
- Any payment/rental/source/DOKU/Midtrans/Payment Bot work.
- Production deploy / migration / VPS / live Telegram.

## DONE LOCAL — RENTAL-WEB-R02 (RentalEntitlement → BotInstance identity link)

Meaning: canonical zero-or-one `BotInstance` identity/control-plane link per
`RentalEntitlement`. **This is not provisioning.**

Verified locally (SQLite/service level):

- DB-model entitlement/customer identity (single FK + composite
  entitlement/customer FK + ownership/customer CHECK, migration
  `e8d7c6b5a4f3`, parent `c8f3d2a5e1b7`);
- idempotent rental-backed BotInstance creation;
- fail-closed conflicting retry (`RentalEntitlementInstanceError`), never a
  silent second identity;
- deterministic entitlement → instance lookup;
- effective-expiry lookup (status + `expires_at`, no scheduler);
- OWNER Web visibility of the linkage;
- one `rental.bot_instance.link_entitlement` audit event per linkage;
- backend regression PASS: full suite `1686 passed / 24 skipped`.

### REAL POSTGRESQL GATE — PASS

Environment blocker is resolved: the owner supplied a disposable loopback
database, so the previously SKIPPED suites **actually ran** against PostgreSQL
18.6 on `127.0.0.1:5432`, database `viralinmas_r02_test`, with
`APP_ENV=test`, `RENTAL_LINK_POSTGRES_TEST=1`,
`RENTAL_ENTITLEMENT_POSTGRES_TEST=1`. `viralinmas_dev`, production, the VPS,
PostgreSQL service/config, `pg_hba.conf`, Docker, and `.env` were not touched.

- `tests/test_bot_instance_rental_link_postgres.py` and
  `tests/test_rental_entitlement_postgres.py`: **3 passed / 0 skipped**, run
  twice (before and after the migration roundtrip).
- Concurrency: two sessions released from a barrier both inserted; exactly one
  insert survived and the other hit SQLSTATE `23505` on
  `uq_bot_instances_rental_entitlement`. Both callers got the same canonical
  instance, neither raised, and the losing session remained usable (no aborted
  transaction, further read + independent `commit()` OK).
- Exactly-once state: 1 linked `bot_instances` row, 1 distinct
  `rental_entitlement_id`, 1 matching instance-key row, exactly 1
  `rental.bot_instance.link_entitlement` audit row, no duplicates, no partial
  transaction state.
- Migration roundtrip on `viralinmas_r02_test` only: `upgrade head` →
  `downgrade c8f3d2a5e1b7` → `upgrade e8d7c6b5a4f3` → `downgrade -1` →
  `upgrade head` → `alembic check` = `No new upgrade operations detected.`
  Every intermediate state was verified to contain/omit the column, index, and
  all four R02 constraints correctly.
- DB constraint enforcement, live probes with the rejecting constraint named:
  duplicate linkage → `23505 uq_bot_instances_rental_entitlement`; cross-customer
  pair → `23503 fk_bot_instances_rental_entitlement_customer`; rental link with
  `ownership='internal'` → `23514 ck_bot_instances_rental_requires_customer`;
  unknown `rental_entitlement_id` → `23503 fk_bot_instances_rental_entitlement`.
  Two valid independent linkages were accepted.
- Focused R02 with the PostgreSQL gates enabled: **65 passed / 0 skipped**.
- No code defect was exposed, so **no source change was required**.
- `viralinmas_r02_test` was dropped after the evidence above was captured.

NOT completed — must not be implied anywhere:

- runtime provisioning, token/config intake, start/stop process,
  container/process creation, Telegram network calls, automatic expiry
  enforcement, scheduler/worker;
- production verification of any kind (local PostgreSQL only).

## DONE — Payment Web UX UI01–UI05 (merged)

- UI01: dark operations shell, sidebar persistence, deep-link active visibility, OWNER menu stability, content-only loading, Payment dashboard.
- UI02: Package Management, Promos, Membership Management, Rejoin.
- UI03: Manual Sales, Manual Claims, Transactions, Payments, Orders, Support.
- UI04: Broadcast, Broadcast Jobs, Channels, Settings, Talents, VS Config.
- UI05: User detail, Package detail, final Payment consistency cleanup.

## DONE — Web ↔ Payment Bot Local Integration (merged, previously)

- Promo quota parity (`e2c342b`): promo/manual/support/rejoin memiliki Web parity.
- Package guard parity tests (`e2c342b`): fuzzy matching dihapus dari financial/access finalization; retire/reactivate V1; hard delete disabled.
- Multi-package rejoin compatibility (`2dc8f44`): Web mendukung Bot rejoin contract (selected/owner-selected/eligible packages, final-row semantics, idempotency).
- Shared authority audit PASS: satu baris kanonis `payment_settings`, dual UI untuk `maintenance_mode`, `payment_bot_admins` sebagai baris bersama Bot-admin / Web-Talent, `payment_vs_configs` sebagai konfigurasi bersama. Dual UI bukan double source of truth. Tidak ada code fix.

## DONE — Lainnya (tidak berubah)

- Web Core: arsitektur, security baseline, ops, single Alembic head `e8d7c6b5a4f3` (R02 adds `rental_entitlement_id` on top of `c8f3d2a5e1b7`).
- Payment Web Control: DONE LOCAL / READY FOR PRE-DEPLOY GATE (bukan production verified).
- Public Storefront: katalog, pricing, legal, checkout staging, split storefront contract.
- Monitoring: DONE LOCAL (read/health/alerts; Monitor Bot v1 local).
- Rental commercial entitlement: DONE LOCAL (`c8f3d2a5e1b7`).
- Source purchase/delivery entitlement: DONE LOCAL (`b7e2c1a4d9f0`).

## Verified local baselines (latest)

- Backend: **1686 passed, 24 skipped** (`python -m pytest -q`; unchanged from the pre-gate baseline — R02 introduced no regression).
- Backend focused R02 with PostgreSQL gates enabled: **65 passed, 0 skipped**.
- Frontend: **tsc PASS, lint PASS, build PASS** (R02R frontend source unchanged by this gate).
- Payment Bot: **425 tests PASS**.
- Real PostgreSQL gate: **PASS** — 3 passed / 0 skipped, plus a successful
  `c8f3d2a5e1b7` → `e8d7c6b5a4f3` → downgrade → re-upgrade → `alembic check`
  roundtrip and live constraint-enforcement probes.

## Payment channel contract

- Manual payment Payment Bot dan DOKU payment Web adalah kanal yang sengaja terpisah.
- Web dan Payment production memakai satu PostgreSQL contract (mode shared).

## PROSES

- Customer Portal: shell + read APIs + Telegram login ada; belum DONE.
- Auth: baseline DEV/OWNER/ADMIN + customer Telegram auth ada; WEB-AUTH-01 (DB-backed login rate limit + admin self-service session management + audit + security UI) DONE LOCAL; email-provider auth hardening (AUTH-003..008/010) masih PLANNING.
- Commerce COM-008/009/010: DOKU sandbox + webhook + checkout ada; real SUCCESS → webhook → PAID belum terbukti.
- Backup: read API OWNER-only ada; trigger/restore dan off-server/cloud belum lengkap.

## Production-only verification (UNVERIFIED, bukan blocker lokal)

- `PAYMENT_STORAGE_BACKEND` harus dikonfirmasi `postgres` di production.
- Jika production memakai `sqlite`, halaman manajemen Web tidak mengendalikan runtime state Bot.

## PARKED

- MEDIA → WEB integration PARKED (bot belum siap).
- MENFESS → WEB integration PARKED (bot belum siap).
- RENTAL continuation/provisioning PARKED. RENT-004 Isolated Instance Provisioning = PLANNING; R02 identity link is not provisioning.
- SOURCE continuation/storage implementation PARKED.
- Production deploy PARKED (belum diotorisasi).
- Production migration PARKED (belum diotorisasi; local `c8f3d2a5e1b7` vs reported prod `c4a91f2e7b60`).
- Payment Bot UX/UI re-audit oleh owner di luar repo ini; jangan anggap UX final.

## NEXT

- WEB-AUTH-01 is complete local. The next auth boundary is the
  email-provider-driven production hardening (AUTH-003/004 owner verified-email
  login, AUTH-005/006/007 admin invite/activation, AUTH-008 granular
  permissions, AUTH-010 sensitive-action re-auth) — **not started**.
- RENTAL-WEB-R02GATE remains complete; R03 runtime provisioning is the next
  technical boundary but **must not be started** (owner PARKED).
- HOLD per owner instruction except active Auth/Security work. Payment Web
  remains HOLD/PARKED.
- PRE-DEPLOY-GATE diperlukan sebelum deploy di masa depan, tapi bukan active
  next batch kecuali owner eksplisit memilih deployment preparation.
