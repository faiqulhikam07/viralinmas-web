# VIRALINMAS — Changelog

This changelog records stable/merged milestones only. Active work belongs in
`docs/CURRENT_TASK.md`; portfolio status belongs in the Master Checklist.

## 2026-10-08

### WEB — VIR-WEB-009 — Pre-deploy QA via VPS Staging

- Isolated VPS staging validated at `/opt/viralinmas-web-staging` with dedicated API/frontend ports and staging PostgreSQL data/credentials; production WEB remained outside the QA runtime.
- Final automated gates: backend **1915 passed / 26 skipped**, PostgreSQL approval-race PASS, Alembic PASS, frontend lint/build PASS, and deployment-contract checks PASS.
- Chromium customer/OWNER QA PASS for anonymous auth gate, QRIS manual approval, DANA rejection, proof validation/download, cross-customer ownership isolation, fresh OWNER re-auth, canonical PAID, exactly-once entitlement, queue cleanup, and customer portal/history smoke.
- Responsive browser QA PASS at **1440x900 / 768x1024 / 390x844**. QA harness was corrected to ignore only the expected anonymous/pre-login 401 auth probes while retaining runtime error guards.
- Final verdict: **READY FOR PRODUCTION**. This is a staging/pre-deploy verdict only; no real-money/provider-live action or production deployment was performed by this task.

### WEB — VIR-WEB-008 — Commerce Manual Payment + Deploy Readiness

- QRIS/DANA manual memakai order/payment Commerce, allowlist offer tertutup secara default, instruksi runtime, bukti privat, queue dan keputusan OWNER dengan re-auth. Approval memakai sinkronisasi order dan entitlement canonical; reject tidak memberi entitlement.
- Bukti PNG/JPEG/PDF maksimal 2 MB, ownership customer, audit, replay dan approval serentak diuji. Katalog demo tetap terpisah dari pembayaran nyata; gateway live tetap PARKIR.
- Merge ke `main` pada `dd566b1983402e728c6efffc6d16cabc67225d99`. CI branch [37657932416](https://github.com/faiqulhikam07/viralinmas-web/actions/runs/37657932416): backend 1915 passed / 26 skipped, PostgreSQL race 1 passed, Alembic upgrade/head/check PASS, frontend lint/build PASS, deployment configuration PASS.
- Browser QA, staging, transaksi nyata, dan production deployment tidak dijalankan; status runtime UNVERIFIED.

## 2026-10-04

### Web — FINAL-AUTH-CLOSEOUT — AUTH-003 s.d. AUTH-011 selesai

- Stable on `main` after this branch: WEB-AUTH-01 s.d. 10 plus the Final Auth closeout
  branch `final/auth-closeout` (base `e730941`).
- `AUTH-003` s.d. `AUTH-011` **DONE at code + automated-verification level**:
  production-ready OWNER verified-email + password login behind an explicit operator
  rollout flag, OWNER email verification, ADMIN pending/invitation state, OWNER approval,
  ADMIN email verification + password activation, granular ADMIN permissions, DB-backed
  login rate limiting, fresh OWNER re-auth for sensitive actions, and customer Telegram
  passwordless identity. Provider-neutral password reset is implemented and audited.
- Alembic drift closed: migration `7a8b9c0d1e2f` drops the redundant
  `admin_auth_tokens_token_hash_key` unique constraint. `5e6f708192a3` had created both a
  table-level `UNIQUE (token_hash)` constraint and the unique index
  `ix_admin_auth_tokens_token_hash` on the same column, while the model declares only the
  unique index. Uniqueness is still enforced by the index (duplicate insert is rejected);
  no column, type, or row changed, and the downgrade recreates the constraint.
- `AUTH-010` now covers **61** high-risk control-plane mutations, and the coverage matrix
  is self-verifying: `test_covered_matrix_matches_every_guarded_route` compares
  `COVERED_MUTATIONS` against the real router tree and fails on any divergence. The
  previously untested `POST /payment/talents` create was added.
- Fixed a real break: the payment admin surfaces (broadcast templates, channels, package
  management, promos, talents, VS config) had never sent `owner_password`, so those forms
  failed closed with `422`/`403` even though the backend required the proof. All of them now
  prompt `Password OWNER saat ini`, disable the action while empty, and clear the field
  after each attempt — 25 covered admin pages in total.
- Validation: targeted Auth **261 passed**; full backend **1907 passed / 25 skipped /
  0 failed**; AUTH-011 opt-in PostgreSQL concurrency module **4 passed**;
  `alembic current` `7a8b9c0d1e2f (head)`; `alembic check` **No new upgrade operations
  detected**; fresh `base → head` upgrade, one-step downgrade, and re-upgrade all PASS on
  a disposable DEV/test PostgreSQL database; frontend `tsc --noEmit`, `npm run lint`, and
  `npm run build` PASS; deployment configuration validation PASS.
- Manual owner verification that cannot be automated is handed over once at this
  checkpoint: real auth e-mail delivery, the production rollout flag, and browser
  confirmation of the newly converted payment pages.
- No production deployment, production migration, VPS mutation, live Telegram/provider
  action, tag, or release was performed.

## 2026-09-27

### Web — PAYMENT-UX-CLOSEOUT02 — Payment Web UX UI01–UI05 Final Closeout

- Stable on main: `2bb40ea` (`feat(payment): polish communication and detail ux`).
- Payment Web UX UI01–UI05 completed and final browser QA PASS (local, non-production):
  - UI01: dark operations shell, sidebar persistence, deep-link active visibility, OWNER menu stability, content-only loading, Payment dashboard.
  - UI02: Package Management, Promos, Membership Management, Rejoin.
  - UI03: Manual Sales, Manual Claims, Transactions, Payments, Orders, Support.
  - UI04: Broadcast, Broadcast Jobs, Channels, Settings, Talents, VS Config.
  - UI05: User detail, Package detail, final Payment consistency cleanup.
- Final QA baseline: **90/90 fresh-load cases**, **84 client-side navigations**, viewports **1440 / 1024 / 390**, **dark + light**, **no body horizontal overflow**, **internal table scrolling verified**, **sidebar reset: NO**, **white flash: NO**, **shell teardown: NO**, **JS exceptions: 0**, **hydration errors: 0**.
- Coverage limitation: detail routes with no DEV records were not runtime-tested.
- Status lock (unless owner instruction supersedes):
  - WEB ↔ PAYMENT LOCAL INTEGRATION = DONE
  - PAYMENT BOT = DONE LOCAL / HOLD
  - PAYMENT WEB UX = DONE LOCAL
  - NEW PAYMENT FEATURES = HOLD
  - GENERAL WEB DEVELOPMENT = HOLD
- Production verification remains separate. Do not claim production UX/runtime validation.
- Next state: HOLD / awaiting owner-selected next domain. Technical Lead will choose next project/domain separately.
- No live Telegram execution or production deployment/verification was performed.

## 2026-09-20

### Web — P14A / PAY-023 Broadcast Channel/Group Strict-Green Parity

- Stable on main: `99fb560` (`feat(payment): add strict-green channel group
  broadcast`).
- Added `channel_group` audience with backend-authoritative strict-green
  eligibility for discovery, planning, and every worker attempt/retry.
- Recipient user/chat snapshot, target fingerprint, and idempotency safeguards
  are persisted through migration `1e2f3a4b5c6d -> 2f4a6c8e0b1d`.
- Evidence: targeted **111 PASS**; full backend **1349 passed / 17 skipped**;
  frontend lint, TypeScript, and production build PASS; browser QA
  desktop/tablet/mobile PASS; disposable PostgreSQL 18.4 fresh/old-head proof
  PASS.
- No live Telegram execution or production deployment/verification was
  performed.

## 2026-09-19

### Web — P12 / PAY-022 Payment Web Finalization (Latest Payment Parity V2)

- Stable on main: `b20f628` (feat(payment): finalize web parity v2),
  branch `feat/payment-web-finalization-v2` (base `656ec75`). Payment
  reference: `payment-bot` main @ `93281f3` (bukan commit WEB).
- PAY-022 Broadcast Selective Parity Cleanup sebagai write/read contract
  split: NEW broadcast WEB hanya `all_users` ("Semua User Bot") dan
  `active_members` ("Semua User / Member VIP"); audience legacy
  `pending`/`package` ditolak (422) di schema dan boundary API; historical
  job `pending`/`package` tetap readable/dispatchable dan recipient snapshot
  lama tetap usable tanpa rewrite dan tanpa migration.
- Tanpa migration: Alembic single head tetap `1e2f3a4b5c6d`;
  `alembic check` clean.
- Evidence: disposable PostgreSQL 18.4 (`127.0.0.1:55480`,
  `viralinmas_pay022_test`, trust-auth; cluster owner 5432 tidak disentuh,
  cluster dihapus setelah proof): fresh `alembic upgrade head` → single
  head, `alembic check` clean, PAY-022 end-to-end 12 checks PASS, B09B PG
  **27 PASS**. Tests: PAY-022 **31**, broadcast audience parity **32**,
  B09B hardening **31**, recovery regression **19**; full backend
  **1328 passed / 17 skipped**. Frontend: eslint, `tsc --noEmit`, dan
  `next build` PASS (38 route).
- Browser QA (Playwright + Edge headless, isolated production build,
  backend `APP_ENV=test` :8001): OWNER dan ADMIN pada 1440x900, 768x1024,
  dan 390x844 — **6/6 PASS**; hanya audience baru selectable di plan form,
  label legacy `Pending (legacy)` / `Package (legacy) #5` readable, RBAC
  respected, tanpa horizontal overflow dan tanpa console/runtime error
  tidak terduga.
- Recovery audit Payment `93281f3`: behavioral delta hanya di payment-bot;
  WEB tidak terdampak dan tidak memerlukan source change.
- Production deployment/verification not performed; no Telegram live
  execution; production untouched. Payment WEB development finalizable;
  production-only gates tersisa (provider verification, deployment,
  production migration verification) adalah fase berikutnya dengan
  owner authorization.

## 2026-09-18

### Web — AdminCN Control-Plane Redesign + Custom Select + Analytics Blocker

- Stable on main: `5b7cc37` (feat(frontend): finalize AdminCN control
  plane redesign) + `c4052e0` (fix(analytics): handle timezone-aware
  retention data), fast-forward merged; main @ `267d9d5`.
- AdminCN control-plane visual redesign: design-system rewrite di atas
  vocabulary kelas 29 route (token `--radius: 0.625rem`, kontrol 36px,
  sidebar 16rem, topbar sticky 57px, kartu, tabel flush, badge); dark dan
  light terverifikasi di halaman nyata; `package.json` tidak berubah
  (Next.js `^15.2.0`, React `^19.0.0`, tanpa dependency baru).
- Responsive dark/light shell: drawer off-canvas mobile, no horizontal
  overflow di 1440x900 / 768x1024 / 390x844.
- Reusable custom Select (`frontend/components/select.tsx`) menggantikan
  native selects: 19 controls / 11 routes, native select scan = 0;
  keyboard/Escape/click-outside/ARIA; Chromium QA PASS.
- Analytics timezone retention fix: aware-UTC snapshot + normalisasi
  `_as_aware_utc`; `/analytics/overview` 200 pada DB berisi transaksi
  `user_id`; regresi baru 5 PASS.
- Auth/data failure separation di `/analytics`, `/bots`, `/audit-logs`:
  hanya kegagalan auth yang redirect `/login`; kegagalan data menampilkan
  error state + retry.
- Evidence: backend 1178 passed / 16 gated skips / 0 failed; Alembic
  single head + check clean; frontend eslint / `tsc --noEmit` /
  `next build` PASS (29 route).
- Production deployment/verification not performed; no Telegram live
  execution; production untouched.

### Web — Monitor Bot V1 (MON-001..MON-009)

- Stable on main: `5753b9e` (feat(ops): add monitor bot v1). MON-010
  remote destructive controls DEFERRED (bukan V1).
- MON-001: config fail-closed `MONITOR_BOT_*` (token namespace sendiri,
  terpisah dari payment token), transport injectable, runner
  `scripts/run_monitor_bot.py` (`--once`, `--dry-run`, loop bersih, fail fast).
- MON-002..007: read commands `/status /bots /alerts /queues /backups /incidents`
  di atas existing domain services (tanpa duplicate logic); `/queues` read-only
  tanpa retry; output credential-free dan bounded.
- MON-008: notifikasi WARNING/CRITICAL dengan dedupe durable
  (`monitor_alert_deliveries`, migration `f3a7c9e1b5d2`): SENT restart-safe
  tidak dikirim ulang, FAILED/AMBIGUOUS backoff, recovery tanpa flood.
- MON-009: `/ack alert <id>` + `/ack incident <nomor>` reuse existing
  acknowledgement service (idempotent, audited atas AdminUser mapped,
  stale-mapping deny terpusat).
- Evidence: targeted 69 PASS; PG proof 4 PASS; combined ops/backup/monitor
  231 PASS; full backend 1166 PASS / 16 skipped / 0 failed; `alembic check` clean.
- Production untouched; production deployment not performed; no Telegram live
  execution.

## 2026-09-17

### Web — Phase 2C Operational Monitoring

- Stable on main: implementation `672cc50` (feat(ops): add operational
  monitoring foundation) + follow-up `d46ca8f`; continuity checkpoint `522054e`.
- OPS-007: read-only queue health summary over `telegram_actions`,
  `broadcast_jobs`, `expiry_notifications`; dead-letter classification with
  deterministic fingerprints; ambiguous delivery (delivery_started_at /
  delivery_checkpoint) escalated CRITICAL and never auto-retried.
- OPS-008: stdlib-only disk/memory/process monitoring (no psutil, no shell);
  thresholds validated 0 < warning < critical <= 100.
- OPS-009: stdlib TLS probe with verification ENABLED; configured domains
  only (`OPS_TLS_DOMAINS`, SSRF-safe); automated suite never touches the
  public internet.
- OPS-010: release/migration drift detection from env config + alembic
  metadata (no Git executable).
- Read-only APIs `/operations/queues|system|tls|release` (ADMIN/OWNER) +
  one-shot collector `scripts/run_operations_checks.py` (+dry-run) +
  runbooks QUEUE_FAILURE_RECOVERY & OPERATIONS_MONITORING.
- No new migration (reuses Phase 2A schema).
- Evidence: monitoring tests 46 PASS; combined targeted 162 PASS; full
  backend 1104 PASS / 15 gated skips / 0 failed; collector smoke on real PG.
- Production untouched; production scheduling/deployment not performed; no
  Telegram live execution.

### Web — Phase 2B Backup + Restore Foundation

- Stable on main: implementation `b6498f3` (feat(ops): add backup and restore
  foundation) + retention/restore hardening `00d1afd`
  (fix(ops): harden backup retention policy).
- Migration `b7c4d1e9f2a3` (backup_records); Alembic check clean.
- OPS-004: PostgreSQL custom-format pg_dump backup; SHA256 checksum +
  credential-free manifest; BackupRecord model; conservative retention using
  the canonical backup-key UTC timestamp (not filesystem mtime);
  keep_last + keep_days via conservative intersection; malformed timestamps
  fail closed; managed artifacts only. Production scheduler/cron NOT deployed.
- OPS-005: Filesystem off-server provider foundation (upload + checksum
  verification; traversal/unmanaged keys refused). Real Google Drive / cloud
  integration remains pending.
- OPS-006: isolated real PostgreSQL restore drill — separate source/target
  endpoint, localhost/127.0.0.1/::1 alias normalization, connected target
  identity verified before destructive DDL, corrupt dump fails safely,
  `restore_tested_at` only on PASS, repeated restore/reset contract proven.
- Evidence: backup targeted 78 PASS; operations regression 53 PASS
  (131 combined); real PostgreSQL 3 PASS; full backend 1058 PASS /
  15 expected gated skips / 0 failed.
- Production untouched; production scheduling/deployment not performed; no
  Telegram live execution.

### Web — Phase 2A Operations Foundation

- Stable on main in commit `36eea63`.
- Unified health model with heartbeat/status tracking.
- INFO/WARNING/CRITICAL alert lifecycle with PostgreSQL-safe active-alert
  fingerprint dedupe.
- Incident open/acknowledged/resolved lifecycle.
- OWNER mutation RBAC with audit coverage.
- Migration `a3f6c9b2d5e8`; Alembic check clean.
- Evidence: service 34 PASS, operations/API 52 PASS, real PostgreSQL 7 PASS.
- Full backend: 979 PASS / 14 expected gated skips / 0 failed.
- Production untouched; no deployment and no Telegram live execution.

### Web — B12 PostgreSQL Production-Snapshot Rehearsal (stable main)

- Commits:
  - `265a051` — test(payment): add B12 postgres rehearsal and roundtrip
  - `fbd52ee` — docs(payment): checkpoint B12 rehearsal readiness
  - `e4fd44b` — docs(payment): close B12 snapshot rehearsal (stable main checkpoint)
- Merged to main; stable on main.
- Production backup verification:
  - Latest available canonical backup archive: `VIRALINMAS-DOMAINESIA-BACKUP-2026-09-14.tar.gz` (2026-09-14)
  - SHA256 checksum verified: `f1509251dcebb5952318596dabe1530f9bb2e24908b97fe6713234a0e66120fa` (PASS)
  - Exact DB member extracted: `VPS-BACKUP/database/viralinmas_prod.dump` (138,970 bytes); unrelated archive members untouched
- Isolated local restore & Alembic upgrade:
  - Restored only to isolated disposable local PostgreSQL (`viralinmas_b12_test`, port 55442, container `viralinmas-postgres-b12-test`)
  - Restored source Alembic revision: `44e43b77a691`
  - Canonical migration path: `44e43b77a691` → `7c9d2b4e6f10` → `8e2f91c6b4a0` → `b04f1a2c3d4e` → `a1b2c3d4e5f6` (PASS)
  - Post-migration Alembic check clean: `No new upgrade operations detected`
- Preservation and schema invariants:
  - Core table row counts preserved pre/post migration: users (668), vip_packages (5), transactions (161), transaction_items (19), member_links (379), manual_claims (0), vip_entitlements (344), broadcast_jobs (0), promos (2)
  - Added columns and tables verified: `broadcast_jobs.execution_requested_by`, `execution_requested_at`, `audience_package_id`, `vip_packages.duration_days`, `vip_entitlements.expires_at`, `promos.is_active`, table `expiry_notifications`
  - Semantic defaults preserved: `duration_days` NULL, `expires_at` NULL, `expiry_notifications` count 0, `promos.is_active = true`, `audience_package_id` NULL
  - Constraints and indexes verified: check constraints `ck_vip_packages_duration_days`, `ck_broadcast_jobs_audience`, `ck_broadcast_jobs_package_id_consistency`, unique constraints and indexes `ux_transactions_transaction_code`, `ux_transactions_one_active_per_user`, `uq_transaction_items_transaction_package`, `ux_member_links_transaction_package_active`, `uq_vip_entitlements_user_package`
- Web ORM read smoke:
  - Read-only ORM queries for `PaymentUser`, `VipPackage`, `PaymentTransaction`, `TransactionItem`, `MemberLink`, `ManualClaim`, `VipEntitlement` PASS without schema or mapping errors
- Safety boundaries:
  - Live production database was never connected or written
  - No Telegram network calls
  - No customer row contents or secrets exposed
  - Production deployment was not performed
- Milestone statement:
  Payment owner-control-plane implementation/rehearsal phase is locally/staging operationally closed according to checklist, while production deployment/verification remains separate.

### Web — B11 Payment Regression + Controlled Telegram E2E (stable main)

- Commits:
  - `9ef15be` — test(payment): harden retry and postgres idempotency
  - `94709e9` — feat(payment): harden B11 staging execution gate
  - `1b20b60` — docs(payment): close B11 staging exit gate (stable main checkpoint)
- Fast-forward merged to main; GitHub main verified at `1b20b606601c607ed76a5092ea6a428241738815`.
- Retry and idempotency hardened and verified with real local PostgreSQL.
- Dedicated B11 controlled staging execution pack:
  - Preflight verification
  - Connected DB identity validation
  - Exact fixture seeder
  - Verifier
  - Dedicated staging DB isolation
  - Explicit staging config
- Automated evidence:
  - 62 pack PASS
  - 43 B11 PG PASS
  - Staging/transaction subset 181 PASS / 2 foreign skips
  - Full backend 970 PASS / 10 foreign gated skips / 0 fail
- Controlled live staging reject:
  - Dedicated staging bot and test recipient verified
  - Exactly one eligible live reject action
  - First worker run Processed: 1
  - Telegram reject message received by recipient
  - Transaction status rejected
  - Action completed (`attempt_count = 1`, `completed_at` present, `last_error` absent)
  - Finalize audit exactly once (`payment.transaction.reject.finalize` count = 1)
  - Entitlement count 0
  - Verifier PASS
  - Zero-work rerun and second verification owner-confirmed safe
- Production was not touched. Deployment was not claimed.

## 2026-09-16

### Web — B13 Payment Owner Operations Completion (stable main)

- Implementation commit `87391da` — feat(payment): complete owner operations
  frontend. Stable main checkpoint `ea16461` — docs(payment): checkpoint B13
  owner operations. Fast-forward merged to main; `origin/main` push VERIFIED.
  Frontend only; no backend, API, database, or migration changes.
- Manual Sale/Claim frontend parity: `/payment/manual-sales`,
  `/payment/manual-claims`, `/[claim_code]` — OWNER-only UX with exact user/
  package lookup, backend-authoritative price, explicit confirmation, stable
  `request_id` retry, double-submit guard, truthful states.
- Support reply/close/reopen frontend parity: `/payment/support` — OWNER-only
  mutations, truthful queued-not-delivered wording, explicit close/reopen
  confirmations, backend authority for lifecycle, reopen local/no-outbox.
- Rejoin owner frontend parity: `/payment/rejoin` — pending/all requests tabs,
  detail/readiness/blocker inspection, approve/reject with literal `APPROVE`
  confirmation, backend `can_approve`/blockers authoritative, busy guard.
- Stable `request_id` retry hardening: unchanged-payload retries reuse
  `request_id`; material payload change generates new one; success clears it.
- Senior review PASS; micro-hardening PASS; focused backend regression 100 PASS
  (9 skipped); frontend lint PASS; frontend build/type validation PASS;
  Next.js production build PASS; `git diff --check` PASS.
- Production was not verified. Deployment was not claimed.

### Web — B14 Payment Closeout (DONE / MERGED / STABLE ON MAIN)

- Implementation commit `bdb0519` — feat(payment): harden lifecycle closeout.
- Package lifecycle V1: retire/reactivate only; hard delete disabled;
  PATCH is_visible rejected; reactivate validates usable access.
- Channel lifecycle V1: retire/reactivate only; hard delete disabled;
  bound/inactive channels blocked; identity mutation safety with row-level locking.
- No migration required; all checks verified locally on disposable PostgreSQL 16.
- Senior final review PASS; Astra adversarial recheck PASS (one P2 fixed).
- Frontend typecheck/lint/build PASS; full backend 864 PASS / 10 skipped.
- Alembic check: no new upgrade operations; `git diff --check` PASS.
- Stable main `6475e69` — docs(payment): closeout B14; merged and verified.
- Production not verified; not deployed.

## 2026-09-15

### Web — B10 Payment User Control Center consolidation

- Implementation commit `51532c6` — feat(payment): consolidate user control
  center. Frontend-only consolidation; no backend, API, database, or migration
  changes.
- Resolved package names for entitlements and member links using existing
  `getPaymentPackages()` data with safe fallback to `Package #<id>`. Works for
  both OWNER and ADMIN roles.
- Added entitlement empty state ("Belum ada entitlement.") and audit log empty
  state ("Tidak ada audit log.").
- Telegram Action and Audit Log previews now show truthful count indicators:
  "Menampilkan X dari Y action" and "Menampilkan X dari Y aktivitas yang dimuat".
- User-scoped navigation: "Buka Telegram Actions" and "Buka Semua Audit Log"
  links now preserve `?user_id=<id>` context.
- Telegram Actions page accepts valid positive `?user_id=` query parameter;
  initial load filtered, pagination preserves filter, Apply Filter still works,
  invalid query fails safely.
- Audit Logs page accepts valid positive `?user_id=` query parameter; filtered
  UI indicator with "Semua Audit Log" link back to global view.
- OWNER/ADMIN role behavior preserved; no inline mutations added.
- Recorded evidence: TypeScript PASS, ESLint PASS, Next.js production build
  PASS (24 pages compiled), `git diff --check` PASS, senior final review PASS.
- Production and deployment were not claimed.

### Web — B09D Broadcast Lifecycle / Ops

- Implementation commit `c7c2d32`; stable main checkpoint `58a1717`. Merged
  into main via fast-forward and pushed (`origin/main` VERIFIED); no merge
  commit.
- Hardened broadcast cancel lifecycle with row locking: cancellation allowed
  only while `planned`, not-found on disappeared job, and recipient counts
  reflect only actual `planned` → `skipped` transitions, preserving already
  sent/failed/skipped recipients.
- Preserved owner dispatch lifecycle and idempotency behavior.
- Added API, service, and real PostgreSQL lifecycle coverage.
- Recorded evidence: 35 targeted and 180 broadcast regression tests passed
  (8 skipped); 2 real PostgreSQL lifecycle tests passed (25 deselected) with
  pytest exit code 0; senior final review PASS.
- Telegram live, production, and deployment were not claimed.

## 2026-09-14

### Web — B09C Broadcast Delivery Parity

- Merged into the local main checkpoint through commit `76905ec`; implementation
  commit `bc817dd`.
- Added deterministic HTML-safe splitting and fail-closed Telegram validation.
- Preserved attributed/nested tags and atomic entities across message parts.
- Oversized media captions move to follow-up text without duplicate buttons.
- Recorded evidence: 42 focused, 102 related subset, 804 backend tests with 9
  skips; frontend type/lint/build checks passed.
- Telegram live, production, and deployment were not claimed.

### Web — B09B Broadcast Audience Parity

- Stable implementation commit `5f26bac`.
- Added pending/package audience behavior, package invariant, idempotency and
  PostgreSQL race hardening, plus blocklist retry safety.
- Recorded final senior/adversarial review gates passed.

### Owner development documentation

- Stable documentation checkpoint `3166400` established fresh-PC/warnet setup,
  VS Code profile guidance, Settings Sync safety, and the initial 9Router model.
- Current infrastructure topology is now maintained separately in
  `docs/workspace/INFRASTRUCTURE_CURRENT.md`.

## Earlier stable milestones

- FastAPI + Next.js control plane and shared PostgreSQL schema foundation.
- Payment transaction decision, worker/finalizer, recovery, promo, manual sale,
  support, membership, and broadcast foundations at their recorded verification
  levels.
- Deployment preflight, backup-before-migration, Nginx/TLS, PM2, and readiness
  tooling.

## Rules

- Do not place local-only or untested work here.
- Do not copy CURRENT_TASK status into the changelog.
- Do not claim staging/production without direct evidence.
- Never include secrets, private IDs, or production data.
