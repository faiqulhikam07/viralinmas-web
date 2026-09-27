# CURRENT TASK

DOMAIN: WEB
STATUS: DONE — RENTAL-WEB-R02 DONE LOCAL incl. real PostgreSQL gate
TASK: RENTAL-WEB-R02GATE
Updated: 2026-09-27
Baseline: `main @ 2ec3472`, R02/R02R WIP present uncommitted, nothing staged.

WEB ↔ PAYMENT LOCAL INTEGRATION = DONE
PAYMENT BOT = DONE LOCAL / HOLD
PAYMENT WEB UX = DONE LOCAL
RENTAL-WEB-R02 = DONE LOCAL (real PostgreSQL gate PASS)
RENT-004 Isolated Instance Provisioning = PLANNING
NEW PAYMENT FEATURES = HOLD
GENERAL WEB DEVELOPMENT = HOLD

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
- Auth: baseline DEV/OWNER/ADMIN + customer Telegram auth ada; production hardening belum lengkap.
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

- RENTAL-WEB-R02GATE is complete: real PostgreSQL concurrency proof, migration
  roundtrip, and DB constraint enforcement all PASS. No source fix was needed.
- The next technical boundary is R03 = runtime provisioning design/implementation.
  **Do not start R03 yet.**
- HOLD per owner instruction. General Web development HOLD. Payment Web remains
  HOLD.
- PRE-DEPLOY-GATE diperlukan sebelum deploy di masa depan, tapi bukan active next batch kecuali owner eksplisit memilih deployment preparation.
