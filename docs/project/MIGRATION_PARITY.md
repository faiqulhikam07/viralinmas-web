# Payment Bot -> Web Migration Parity

> **Status dokumen: HISTORICAL REFERENCE.** Migrasi Payment Bot ke Web sudah
> ditutup pada level development. Status per-batch di bawah ini bersifat historis
> dan sebagian sudah SUPERSEDED. Sumber status aktif:
> [`../CURRENT_TASK.md`](../CURRENT_TASK.md) dan
> [`../prd/VIRALINMAS_MASTER_CHECKLIST.md`](../prd/VIRALINMAS_MASTER_CHECKLIST.md).
> Split production was deployed later (owner-provided baseline `0769c2f`;
> details in the active sources above). Historical per-batch statements below
> remain evidence of what had or had not been verified at each checkpoint; they
> are not the current deployment status.

Status ini mengikuti `payment-bot` sebagai baseline final business logic.

## Selesai / tersedia

- Shared PostgreSQL model dan Alembic migration.
- Payment monitoring, users, packages, memberships, channels, settings.
- Telegram action/outbox dan membership worker.
- Broadcast template/job/worker.
- `main_caption` Payment Settings tersedia melalui API dan UI.
- Talent Payment Bot (`payment_bot_admins`) punya API/UI terpisah dari akun ADMIN website.
- Transaction decision Batch 1: readiness API, OWNER-only explicit `APPROVE`/`REJECT`, audited outbox, dan UI detail transaksi.
- Transaction decision Batch 2: worker/finalizer contract v2, exact transaction items, personal/static access, delivery checkpoint, approved/rejected finalization, promo finalization, expiry-aware entitlement, dan production safety gates. Development tetap non-live.
- Transaction recovery B03A/B: ambiguous retry guard dan recovery readiness selesai. B03C+D OWNER API/manual resolution DONE / LOCAL PASS (automated), 139 related tests passed; commit `d8f6383` sudah dalam `origin/main`. Endpoint menyimpan recovery + audit atomik dan tidak mengirim Telegram; DELIVERED memberi satu claim finalisasi tanpa resend. Detail: [audit B03C+D](../audits/BATCH_03CD_TRANSACTION_RECOVERY_AUDIT.md).
- B03E disposable PostgreSQL recovery harness DONE / LOCAL PASS pada commit `fcc4b2e`, sudah dalam `origin/main`: JSONB, SKIP LOCKED, retry cap, recovery safety/liveness PASS; 9 PG tests + 93 related regression passed (historical). Detail: [audit B03E](../audits/BATCH_03E_POSTGRES_RECOVERY_AUDIT.md).
- B03F Telegram staging-readiness dan controlled happy-path selesai pada level
  **STAGING PASS** menurut evidence owner yang tercatat: isolated staging DB/bot/
  recipient, one worker candidate, exit 0, message diterima, transaction/action/
  entitlement/audit state tervalidasi. Ini bukan production verification atau
  universal exactly-once proof. Detail: [audit B03F](../audits/BATCH_03F_TELEGRAM_STAGING_READINESS_AUDIT.md).
- B04-H backend promo lifecycle + reservation integrity: `is_active BOOLEAN NOT NULL DEFAULT TRUE`, owner lifecycle endpoint, AuditLog activate/deactivate, reservation idempotency, quota consistency, dan legacy promo-release hardening. Bukti lokal/non-production telah terbukti; migration `b04f1a2c3d4e_add_promo_lifecycle.py` berhasil dieksekusi pada disposable local real PostgreSQL. Ini adalah **LOCAL REAL POSTGRESQL PASS**, bukan production migration verification.
- B04 backend foundation sudah committed/pushed pada commit `1740bae` (`feat(payment): add promo management API foundation`).
- B04 frontend Promo Management sudah menyediakan OWNER list/create/edit/lifecycle,
  fixed/percent validation, inactive state, dan request-state guard. CORS
  PUT/PATCH, TypeScript, ESLint, serta Next.js build telah PASS; promo backend
  targeted **21 passed**.
- B05 Manual Sale / Manual Claim: **LOCAL COMPLETE / WEB OWNER PARITY VERIFIED**.
  Backend: OWNER-only create/redeem API, canonical `manual_owner` transaction + exact
  item snapshot, transaction decision outbox, finalizer/entitlement reuse,
  deterministic replay, atomic claim completion, audit, promo-safe (12 targeted,
  248 payment regression, dan 2 disposable PostgreSQL concurrency tests PASS).
  Frontend (B13): OWNER-only UX pada `/payment/manual-sales` dan `/payment/manual-claims`
  serta `/[claim_code]`; exact user lookup, exact package selection, backend-authoritative
  price/finalization, explicit confirmation, stable request_id per unchanged payload
  (retry reuses request_id, material change generates new request_id, success clears),
  double-submit guard, truthful transaction/action states, explicit REDEEM confirmation;
  lint/build PASS. Production belum diverifikasi / out of scope.
- B06 Support Actions: **LOCAL COMPLETE / WEB OWNER PARITY VERIFIED**.
  Backend: OWNER-only reply/close/reopen memakai lifecycle existing `open/replied/closed`,
  row lock ticket, deterministic outbox idempotency, audit, exact user target,
  delivery checkpoint, dan fail-closed ambiguous no-resend (32 targeted, 269 payment
  regression, dan 3 disposable PostgreSQL concurrency/claim tests PASS).
  Frontend (B13): OWNER-only actions pada `/payment/support` (reply, close, reopen);
  truthful wording (queued != delivered), explicit close/reopen confirmations,
  double-submit blocked, backend remains authority, reopen correctly shown as
  local/no-outbox operation, no browser Telegram execution; lint/build PASS.
  Telegram live / production tetap belum diverifikasi.
- B07 Rejoin / Restore management: **LOCAL COMPLETE / WEB OWNER PARITY VERIFIED**.
  Backend: pending/all rejoin service, readiness, blocker inspection, approve/reject
  API, audited outbox, deterministic replay, real PostgreSQL tests PASS.
  Frontend (B13): `/payment/rejoin` OWNER management; pending/all requests tabs,
  detail/readiness and blockers display, approve and reject actions, exact user/package
  identity, backend `can_approve`/blockers authoritative (no frontend entitlement-rule
  duplication), approve requires literal `APPROVE` confirmation, busy/double-submit guard,
  queued Telegram action not represented as completed membership; lint/build PASS.
  Production out of scope.
- B13 Payment Owner Operations Completion: **DONE / MERGED / STABLE ON MAIN**
  (implementation `87391da`, stable main checkpoint `ea16461`, fast-forward merged
  to main, `origin/main` push VERIFIED). Menutup major
  frontend gaps untuk B05, B06, dan B07: Manual Sale (`/payment/manual-sales`),
  Manual Claims (`/payment/manual-claims`, `/[claim_code]`), Support Actions
  (`/payment/support`), Rejoin Management (`/payment/rejoin`), serta owner navigation
  dan user detail links (`/payment/users/[user_id]`). Senior review PASS,
  micro-hardening PASS; 100 backend regression PASS (9 skipped), frontend lint/build PASS.
  Production out of scope.
- **P12 / PAY-022 Broadcast Selective Parity Cleanup (latest payment parity V2):**
  **DONE / MERGED / STABLE ON MAIN @ `b20f628`** (branch `feat/payment-web-finalization-v2`, base `656ec75`;
  Payment reference: `payment-bot` main @ `93281f3`, bukan commit WEB). Write/read
  contract split historis: NEW broadcast hanya `all_users` / `active_members`; legacy
  `pending`/`package` ditolak (422) untuk NEW plan; historical job saat P12 tetap
  readable/dispatchable dan recipient snapshot lama tetap usable tanpa rewrite dan
  tanpa migration (Alembic single head `1e2f3a4b5c6d`, `alembic check` clean).
  Disposable PostgreSQL 18.4 (`127.0.0.1:55480`, trust-auth, dihapus setelah proof):
  fresh upgrade → single head, PAY-022 end-to-end 12 checks PASS, B09B PG 27 PASS.
  Full backend **1328 passed / 17 skipped**; frontend lint/tsc/build PASS; browser QA
  OWNER/ADMIN × desktop/tablet/mobile **6/6 PASS**. Recovery audit Payment `93281f3`:
  fix `cursor` bug pada `services/recovery_service.py` milik payment-bot — WEB tidak
  terdampak dan tidak memerlukan source change. Keputusan Channel/Grup Telegram-only
  pada P12 disupersede oleh PAY-023; Test ke Saya dan premium/custom emoji capture
  tetap Telegram-native. Production NOT DEPLOYED / NOT VERIFIED; production-only gates:
  production payment-provider/live callback verification (provider canonical belum
  dibuktikan), deployment, dan production migration verification.
- **P14A / PAY-023 Broadcast Channel/Group Strict-Green Parity:** **DONE / MERGED /
  STABLE ON MAIN @ `99fb560` / LOCAL VERIFIED / NOT PRODUCTION VERIFIED**.
  Owner instruction terbaru
  secara eksplisit memperluas kontrak P12: NEW Web audience kini menambah
  `channel_group`; `pending`/`package` tetap legacy-read tetapi fresh undispatched
  legacy plan ditolak. Discovery memakai `payment_channels` + `vip_packages`, lalu
  predicate strict-green backend yang sama dipakai discovery/planning/worker.
  Recipient user/chat memakai exactly-one constraint, snapshot JSONB, uniqueness,
  dan target fingerprint. Alembic `2f4a6c8e0b1d` linear dari `1e2f3a4b5c6d`;
  disposable PG18 fresh/old-head/downgrade-roundtrip/check PASS. Targeted 111,
  full backend **1349 passed / 17 skipped**, frontend lint/tsc/build PASS, isolated
  browser QA desktop/tablet/mobile PASS. No production/live Telegram/deploy.
- **P14 Payment WEB Production Readiness Preparation:** **DONE / MERGED /
  STABLE ON MAIN @ 0eafcd0** / LOCAL PREPARATION VERIFIED / NOT PRODUCTION
  VERIFIED / NOT DEPLOYED** pada `chore/payment-production-readiness-v2` @
  `f37f172`, berbasis `41c8a7b`. Backup/restore portability blocker diperbaiki
  dan dibuktikan dengan local PostgreSQL 18.4 (`3 passed`); Docker tetap opt-in.
  Final security hardening mencakup exact CSRF origins, real auth cookie coverage,
  bounded thread-safe login limiter, dan deploy ordering regression. Production
  backup, deployment, provider/live callback, migration verification, dan live
  Telegram tetap unverified atau memerlukan authorization.

## Sedang dipersiapkan

- B04 Promo Management: **LOCAL COMPLETE / AUTOMATED TESTED / LOCAL BUILD PASS /
  LOCAL BROWSER SMOKE PASS**. Production belum diverifikasi, belum dideploy,
  dan out of scope untuk checkpoint ini.
- B11 regression/Telegram E2E: **SUPERSEDED — sekarang DONE / MERGED /
  E2E-STAGING VERIFIED / STABLE ON MAIN**. Catatan historis: batch ini sempat
  `IN PROGRESS / BLOCKED ON ENVIRONMENT` pada branch
  terpisah `feat/b11-payment-regression-e2e` (commit `9658a0e`, `06e5270`);
  automated retry/idempotency PASS, live controlled reject E2E blocked on staging resources;
  staging resources kemudian diprovision dan controlled staging reject PASS
  (lihat `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md` baris B11).
- B12 PostgreSQL rehearsal / shared roundtrip: **SUPERSEDED — sekarang DONE / MERGED /
  PRODUCTION-SNAPSHOT REHEARSAL VERIFIED / STABLE ON MAIN** (stable main `e4fd44b`).
  Catatan historis: dikerjakan pada branch `feat/b12-operational-closeout`
  (base main `dc81c01`) dan saat itu masih `MERGE PENDING`;
  latest available 2026-09-14 production snapshot restored into isolated local
  B12 DB and upgraded to current head successfully; core table counts preserved,
  constraints/indexes and Web ORM read smoke PASS; live production untouched.
- **B14 Payment Closeout Lifecycle:**
  - **DONE / MERGED / STABLE ON MAIN**
  - implementation: `bdb0519`
  - docs: `2f45f17`
  - package lifecycle V1
  - channel lifecycle V1
  - hard delete intentionally disabled
  - transaction recovery Web parity
  - real PostgreSQL service-lock validation
  - Sol PASS
  - Astra PASS
  - no migration
  - stable main `6475e69`
  - production not verified

Payment LOCAL SOURCE/FUNCTIONAL parity:
PAY-023 DONE / MERGED / STABLE ON MAIN @ `99fb560` / LOCAL VERIFIED / NOT
PRODUCTION VERIFIED di atas menjadi baseline terbaru setelah P12/P13.

- **P13 Payment Web Final Development Closeout:** **DONE / LOCAL VERIFIED /
  STABLE ON MAIN** (implementation checkpoint `7f53ae1`; current docs HEAD
  `310a94f`). Historical work originated from
  `chore/payment-web-development-closeout` at base `b20f628`. Stale-head audit:
  current-head assertions di test PostgreSQL gated kini derive head dari metadata
  migrasi Alembic (`test_operations_postgres.py`, `test_monitor_bot_postgres.py`,
  `test_backup_postgres.py`); referensi historis dipertahankan;
  `docs/architecture/DATABASE.md` direkonsiliasi (development head `1e2f3a4b5c6d`,
  graph/source head ≠ production revision, production NOT VERIFIED; NEW WRITE
  CONTRACT vs LEGACY READ COMPATIBILITY dipisah). Gated PG suites dijalankan di
  disposable PG 18.4 lokal: Operations 11, B03E 9, B04H 1, B05 2, B06 3, B07 15,
  B03F 16, B09B PG 27 + rehearsal 15, B11 42/43 (1 failed artifact Docker), B12 10,
  B14 13, Commerce PG 1; **Backup/restore PG BLOCKED** (butuh Docker container
  pg_restore, Docker tidak terinstal — tidak diklaim PASS). Full backend 1328
  passed / 17 skipped; frontend lint/tsc/build PASS; final automated browser smoke
  39/39 PASS (OWNER/ADMIN × desktop/mobile, label legacy readable, RBAC respected).
  PAYMENT WEB DEVELOPMENT: COMPLETE / LOCAL VERIFIED.

Remaining operational gates (not active while portfolio is paused):
- B12 pre-merge checkpoint / merge to main (SUPERSEDED — sudah merged, stable main `e4fd44b`)
- P12 merge to main (SUPERSEDED — sudah merged, stable main `b20f628`)
- Any production-preparation phase requires a new explicit owner instruction.
- production payment-provider/live callback verification (provider canonical belum dibuktikan; jangan mengklaim gateway tertentu)
- production verification/deployment
- production migration verification

## Transaction approval rule

Web tidak boleh menganggap transaksi selesai hanya karena `status=approved`. Approval harus mempertahankan contract final Payment Bot: provisioning/reuse access, delivery Telegram yang retry-safe, entitlement grant/extend, promo finalization, audit, dan idempotency.

## Audit setelah Transaction Decision Batch 2

Prioritas & status:
1. **B03F Telegram Staging / Non-Production E2E** — controlled staging happy-path PASS; recovery contract, no-resend saat ambiguous, dan produksi tetap terkunci.
2. **B04 Promo Management** — LOCAL COMPLETE / AUTOMATED TESTED / LOCAL BUILD PASS / LOCAL BROWSER SMOKE PASS; production belum diverifikasi, belum dideploy, dan out of scope untuk checkpoint ini.
3. **B05 Manual Sale / Manual Claim** — LOCAL COMPLETE / WEB OWNER PARITY VERIFIED; frontend implemented and validated via B13.
4. **B06 Support Actions** — LOCAL COMPLETE / WEB OWNER PARITY VERIFIED; frontend implemented and validated via B13.
5. **B07 Rejoin / Restore Management** — LOCAL COMPLETE / WEB OWNER PARITY VERIFIED; frontend implemented and validated via B13.
6. **B11 Payment regression + Telegram E2E** — SUPERSEDED: sekarang DONE / MERGED / E2E-STAGING VERIFIED / STABLE ON MAIN (historis: IN PROGRESS / BLOCKED ON ENVIRONMENT, staging resources belum ada saat itu).
7. **B12 PostgreSQL rehearsal / shared roundtrip** — SUPERSEDED: sekarang DONE / MERGED / PRODUCTION-SNAPSHOT REHEARSAL VERIFIED / STABLE ON MAIN (historis: MERGE PENDING; latest available 2026-09-14 production snapshot restored into isolated local B12 DB dan di-upgrade ke head saat itu; core table counts preserved, schema/constraint/ORM checks PASS).
8. **B13 Payment Owner Operations Completion** — DONE / MERGED / STABLE ON MAIN (implementation `87391da`, stable main checkpoint `ea16461`).
9. **Next focus: Payment phase closeout gap audit** (evaluasi exit criteria sebelum closeout Payment phase).
10. Package/channel destructive delete policy.

Batas safety Batch 2:
- Development action `worker_ready=true` tetapi `execution_enabled=false`.
- Production execution memerlukan tiga gate + expected bot ID + exact DB allowlist + CLI `--execute-production`.
- Worker tidak dimasukkan ke PM2 default pada batch ini.
- `package_type=vs` tetap diblokir dari flow approval Payment Bot.
- approval tetap diblokir bila `transaction_items` kosong; fuzzy mapping tidak diperbolehkan.
- ambiguous Telegram delivery tidak auto-resend dan memerlukan recovery manual.
