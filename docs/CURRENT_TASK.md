# CURRENT TASK

DOMAIN: WEB
STATUS: DONE LOCAL — RENTAL-WEB-R03 (isolated provisioning control-plane foundation) incl. real PostgreSQL gate
TASK: RENTAL-WEB-R03
Updated: 2026-09-28
Baseline: `main @ b25f42a`, R03 WIP present uncommitted, nothing staged.

WEB ↔ PAYMENT LOCAL INTEGRATION = DONE
PAYMENT BOT = DONE LOCAL / HOLD
PAYMENT WEB UX = DONE LOCAL
RENTAL-WEB-R02 = DONE LOCAL (real PostgreSQL gate PASS)
RENTAL-WEB-R03 = DONE LOCAL (real PostgreSQL gate PASS)
RENT-004 Isolated Instance Provisioning = IN PROGRESS (control-plane only; runtime executor still not started)
NEW PAYMENT FEATURES = HOLD
GENERAL WEB DEVELOPMENT = HOLD

## DONE LOCAL — RENTAL-WEB-R03 (isolated provisioning control-plane foundation)

Meaning: an OWNER-only, provider-neutral **provisioning request** control plane on
top of the R02 identity link. It freezes the commercial + definition/release
identity of a rental entitlement into one canonical job row.

Implemented:

- `BotProvisioningJob` model + migrations `d9a4e6f1b2c3` (bot instance release
  tracking) and `a4f1c2d3e5b6` (provisioning jobs), linear on the R02 head
  `e8d7c6b5a4f3`; single Alembic head `a4f1c2d3e5b6`.
- Job state machine `PENDING` / `RUNNING` / `SUCCEEDED` / `FAILED` /
  `CANCELLED`, with a partial unique index
  `ux_bot_provisioning_jobs_one_active_per_entitlement` so one entitlement can
  have at most one active job.
- Frozen snapshot: entitlement/customer/product/plan/offer + selected
  definition/release version, immutable after the current release changes.
- OWNER-only `POST /bot-provisioning-jobs` and OWNER-only cancel of a `PENDING`
  job; ADMIN/OWNER read-only list/detail. **No endpoint can set a state** — the
  terminal `SUCCEEDED` state is not reachable from any public/admin route.
- Entitlement readiness contract: inactive, expired, cross-customer chain,
  missing/inactive definition, and wrong/inactive release are all rejected.
- Idempotent enqueue returns the same canonical job; a genuine second active job
  per entitlement is rejected in the database.
- `BotInstanceReleaseHistory` append-only record for explicit release selection
  (OWNER assign; cross-definition release rejected by composite FK).

### Defects found and fixed during the R03 debug session

1. `RentalEntitlement.__table_args__` had **replaced** the R02
   `uq_rental_entitlements_id_customer` instead of adding alongside the new
   `uq_rental_entitlements_id_identity`. The `bot_instances` composite FK
   requires a unique key on `(id, customer_id)`, so every R02 rental test failed
   with SQLite `foreign key mismatch`. Restored both constraints.
2. Two test schema allowlists (`test_bot_instance_rental_link.py`,
   `test_bot_instance.py`) had lost tables the models now reference, so
   `create_all` failed with `NoReferencedTableError`. Allowlists restored to
   include the new table and the existing commerce chain. No assertion changed.
3. The R03 migrations branched from `c8f3d2a5e1b7`, leaving **two Alembic
   heads** (`e8d7c6b5a4f3` and `a4f1c2d3e5b6`) — `upgrade head` would have failed
   for anyone else. Re-parented `d9a4e6f1b2c3` onto `e8d7c6b5a4f3`.
4. Migration `a4f1c2d3e5b6` created a redundant `unique=True` index on
   `job_reference` on top of the `UniqueConstraint`; `alembic check` reported
   model/migration drift. Index is now non-unique, matching the model.
5. **Pre-existing R02 race (not introduced by R03):** in
   `ensure_instance_for_rental_entitlement` the `instance_key` pre-check raised
   `RentalEntitlementInstanceError` immediately, so a concurrent identical
   request that lost the race failed instead of resolving to the canonical
   instance. Verified failing 3/3 on unmodified `main`. The pre-check now runs
   the same idempotent recovery as the savepoint path (re-read the linked
   instance, `_check_intent_conflict`, return it), and the accidentally
   duplicated pre-check block was collapsed to one.
6. The R03 PostgreSQL constraint tests required pre-existing rows
   ("Butuh satu job aktif disposable untuk proof"), so they could not run on a
   fresh disposable database. They now self-seed a canonical chain, matching the
   sibling PostgreSQL tests.

### REAL POSTGRESQL GATE — PASS

Disposable database `viralinmas_r03_test` on `127.0.0.1:5432`, with
`APP_ENV=test`, `BOT_PROVISIONING_POSTGRES_TEST=1`,
`BOT_INSTANCE_RELEASE_POSTGRES_TEST=1`, `RENTAL_LINK_POSTGRES_TEST=1`,
`RENTAL_ENTITLEMENT_POSTGRES_TEST=1`. `viralinmas_dev`, production, the VPS,
PostgreSQL service/config, and `pg_hba.conf` were not touched.

- PG-specific suites **ran, not skipped**: provisioning 2, release tracking,
  rental link, rental entitlement — together with the R02/R03 SQLite suites:
  **95 passed / 0 skipped**.
- Concurrency: the rental-link two-barrier race now yields one canonical
  instance for both callers, the losing session stays usable, and it passed
  3/3 consecutive runs (it failed 3/3 before the fix).
- Exactly-once: one `rental.bot_instance.link_entitlement` audit row per
  linkage, one active provisioning job per entitlement.
- DB constraint enforcement, live probes with the rejecting constraint named:
  duplicate active job → `23505 ux_bot_provisioning_jobs_one_active_per_entitlement`;
  duplicate `job_reference` → `23505 bot_provisioning_jobs_job_reference_key`;
  mismatched entitlement/customer chain → `23503 fk_bot_provisioning_jobs_customer`;
  cross-definition release → `23503 fk_bot_provisioning_jobs_release_definition`;
  negative `attempt_count` → `23514 ck_bot_provisioning_jobs_attempt_count`;
  illegal state label `PROVISIONING` → `22P02` (rejected by the enum).
- Migration roundtrip on the disposable DB only: fresh `upgrade head` →
  `downgrade -1` → `upgrade head` → `downgrade e8d7c6b5a4f3` → `upgrade head` →
  `alembic check` = `No new upgrade operations detected.`
- Both `uq_rental_entitlements_id_customer` and
  `uq_rental_entitlements_id_identity` confirmed present in the live schema.
- Disposable databases were dropped after the evidence was captured.

### R03 contract items NOT met — do not imply

- There is **no `ACTIVE` provisioning state and no `completed_at` column** in
  this WIP. The terminal success state is `SUCCEEDED`, reachable only from the
  internal service, and no manual or admin route can set any state. The
  `PENDING/READY/PROVISIONING/ACTIVE/SUSPENDED/FAILED` state machine and the
  "ACTIVE requires `completed_at`" rule described in the R03 checkpoint are
  **not implemented**. Implementing them is a separate decision, not part of
  this debug pass.
- No runtime executor: no process/container/PM2 provisioning, no token or
  secret intake, no Telegram network calls, no scheduler/worker.
- No production verification of any kind (local PostgreSQL only).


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

- Web Core: arsitektur, security baseline, ops, single Alembic head `a4f1c2d3e5b6` (R02 `e8d7c6b5a4f3` on top of `c8f3d2a5e1b7`, R03 on top of R02).
- Payment Web Control: DONE LOCAL / READY FOR PRE-DEPLOY GATE (bukan production verified).
- Public Storefront: katalog, pricing, legal, checkout staging, split storefront contract.
- Monitoring: DONE LOCAL (read/health/alerts; Monitor Bot v1 local).
- Rental commercial entitlement: DONE LOCAL (`c8f3d2a5e1b7`).
- Source purchase/delivery entitlement: DONE LOCAL (`b7e2c1a4d9f0`).

## Verified local baselines (latest)

- Backend: **1710 passed, 26 skipped** (`python -m pytest -q`). R02 baseline was
  `1686 passed / 24 skipped`; the +24 / +2 delta is the R03 test surface.
- Backend focused R02+R03 with PostgreSQL gates enabled: **95 passed,
  0 skipped**.
- Alembic: single head `a4f1c2d3e5b6`; `alembic check` = `No new upgrade
  operations detected.`
- Frontend: **tsc PASS, lint PASS, build PASS**.
- Payment Bot: **425 tests PASS** (untouched by R03).
- Real PostgreSQL gate: **PASS** — 9 PG-gated tests ran, plus a full
  downgrade/upgrade roundtrip and live constraint-enforcement probes.

## Payment channel contract

- Manual payment Payment Bot dan DOKU payment Web adalah kanal yang sengaja terpisah.
- Web dan Payment production memakai satu PostgreSQL contract (mode shared).

## PROSES

- Customer Portal: shell + read APIs + Telegram login ada; belum DONE.
- Auth: baseline DEV/OWNER/ADMIN + customer Telegram auth ada; production hardening belum lengkap.
- Commerce COM-008/009/010: DOKU sandbox + webhook + checkout ada; real SUCCESS → webhook → PAID belum terbukti.
- Backup: read API OWNER-only ada; trigger/restore dan off-server/cloud belum lengkap.

## Production-only verification (UNVERIFIED, bukan blocker lokal)

- `PAYMENT_STORAGE_BACKEND` harus dikonfirmasi `postgres` di production.
- Jika production memakai `sqlite`, halaman manajemen Web tidak mengendalikan runtime state Bot.

## PARKED

- MEDIA → WEB integration PARKED (bot belum siap).
- MENFESS → WEB integration PARKED (bot belum siap).
- RENTAL runtime provisioning still PARKED. RENT-004 is now in progress at the
  control-plane layer only; the runtime executor is not started.
- SOURCE continuation/storage implementation PARKED.
- Production deploy PARKED (belum diotorisasi).
- Production migration PARKED (belum diotorisasi; local head is `a4f1c2d3e5b6`
  and production is reported behind it — do not migrate production).
- Payment Bot UX/UI re-audit oleh owner di luar repo ini; jangan anggap UX final.

## NEXT

- RENTAL-WEB-R03 is DONE LOCAL: debug of the 26 failures, real PostgreSQL
  concurrency/constraint proof, migration roundtrip, and `alembic check` all
  PASS. WIP is uncommitted and unstaged.
- **Owner decision required** before any further R03 work: decide whether the
  provisioning contract should keep `PENDING/RUNNING/SUCCEEDED/FAILED/CANCELLED`
  (current implementation) or move to the `PENDING/READY/PROVISIONING/ACTIVE/
  SUSPENDED/FAILED` state machine with a `completed_at` requirement. Do not
  implement the latter without an explicit decision.
- The next technical boundary after that decision is the trusted runtime
  executor. **Do not start it yet.**
- HOLD per owner instruction. General Web development HOLD. Payment Web remains
  HOLD.
- PRE-DEPLOY-GATE diperlukan sebelum deploy di masa depan, tapi bukan active next batch kecuali owner eksplisit memilih deployment preparation.
