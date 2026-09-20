# VIRALINMAS MASTER CHECKLIST

**Versi acuan PRD:** 3.0
**Status:** AKTIF — LIVING CHECKLIST
**Terakhir diperbarui:** 20 September 2026

> Checklist ini adalah sumber utama untuk **status implementasi aktual**. Master PRD menentukan arah; checklist ini menentukan apa yang sudah selesai, sedang diverifikasi, direncanakan, atau ditunda.

**Portfolio execution state:** P14A / PAY-023 DONE / MERGED / STABLE ON MAIN @
`99fb560` / LOCAL VERIFIED / NOT PRODUCTION VERIFIED. Status `PLANNED`,
`DEFERRED`, atau `BLOCKED` lain di tabel bukan active task.

## Legenda Status

| Status | Arti |
|---|---|
| `DONE` | Sudah diimplementasikan dan diverifikasi pada level yang disebutkan |
| `VERIFY` | Sudah diimplementasikan/dideliver tetapi masih perlu verifikasi owner/local/staging |
| `IN PROGRESS` | Sedang aktif dikerjakan |
| `PLANNED` | Scope masa depan yang sudah disetujui |
| `DEFERRED` | Sengaja ditunda |
| `BLOCKED` | Belum dapat lanjut karena dependency/keputusan |
| `N/A` | Tidak berlaku |

Tag verifikasi yang digunakan: `CODED`, `UNIT`, `INTEGRATION`, `LOCAL-SMOKE`, `E2E-STAGING`, `PRODUCTION`.

---

# A. Tata Kelola & Dokumentasi

| ID | Item | Status | Catatan |
|---|---|---|---|
| GOV-001 | Master PRD v3.0 menjadi arah utama project | DONE | Disusun ulang dalam Bahasa Indonesia |
| GOV-002 | Living Master Checklist dibuat | DONE | File ini |
| GOV-003 | Workflow local-first + Git batch ditetapkan | DONE | PRD v3.0 |
| GOV-004 | README project wajib diupdate per batch terkait | DONE | Aturan proses |
| GOV-005 | Struktur docs dirapikan menjadi `prd/`, `architecture/`, `project/`, `audits/`, `archive/` | DONE | Batch docs cleanup lokal |
| GOV-006 | Dokumen lama ditandai historical/superseded | DONE | Di `docs/archive/` |
| GOV-007 | DOCX versi PRD disimpan ke Drive | PLANNED | Owner menyimpan artifact |
| GOV-008 | Fresh-PC bootstrap + Chat/Work prompt owner | DONE | LOCAL PASS, konfirmasi owner 2026-09-11: PostgreSQL lokal, `viralinmas_dev`, Alembic head, seed DEV owner, backend/frontend, dan DEV login berhasil |

---

# B. Peran Repository

| ID | Item | Status | Catatan |
|---|---|---|---|
| REP-001 | `payment-bot` = canonical Payment Bot aktif | DONE | Local canonical `C:\dev-vir\payment-bot`; verified local HEAD `27fde24` pada 2026-09-20 |
| REP-002 | Repository Payment legacy diarsipkan lokal | DONE | History Git dan perubahan owner dipertahankan di `_archive/2026-09-11-normalization/` |
| REP-003 | `viralinmas-web` = project platform/control-plane aktif | DONE | Main development |
| REP-004 | Setiap repo memiliki Git history lokal | DONE | Mode development sekarang |
| REP-005 | GitHub remote | VERIFY | Remote saat ini tetap digunakan; rename/ownership normalization menunggu owner dan tidak dilakukan pada batch lokal |
| REP-006 | Standard nama local project aktif | DONE | Empat repo lokal aktif: `viralinmas-web`, `payment-bot`, `media-bot`, dan `menfess`; repo bot berikutnya mengikuti `<nama>-bot` |

---

# C. Payment Bot → Web Migration

## Riwayat batch

| Batch | Scope | Status | Verifikasi |
|---|---|---|---|
| B00 | Documentation cleanup & PRD baseline | DONE | Master PRD/checklist, README, AGENTS, CURRENT_TASK, dan GitHub development remote sudah disinkronkan |
| B01 | Transaction decision queue / request approve-reject owner | DONE | Owner menyatakan `lolos`; LOCAL-SMOKE |
| B02 | Transaction decision worker/finalizer | DONE | CODED; targeted 18 passed; related regression 54 passed; diff-check clean; LOCAL-SMOKE PASS; staging/production belum diklaim |
| B03 | Transaction recovery + disposable staging/E2E harness | DONE | Scope non-production selesai: recovery, real local PostgreSQL, staging isolation/TOCTOU, dan controlled Telegram staging happy-path PASS; production verification dan B11 retry/idempotency di luar scope B03 |
| B03A | Ambiguous retry guard | DONE | Commit `3d5cefa`; pushed menurut handoff owner |
| B03B | Transaction recovery readiness | DONE | Commit `11c8e86`; pushed menurut handoff owner |
| B03C+D | Manual recovery + OWNER API | DONE | LOCAL PASS (automated), reviewed + pushed pada commit `d8f6383`; staging/production tidak diklaim |
| B03E | Disposable PostgreSQL recovery harness | DONE | CODED / AUTOMATED TESTED / LOCAL PASS: PostgreSQL 16 + Alembic head; JSONB/SKIP LOCKED/retry cap/Safety/Liveness PASS; historical 9 PG tests + 93 regression; commit `fcc4b2e` dalam `origin/main`; Telegram staging terpisah di B03F |
| B03F | Telegram Staging / Non-Production E2E | DONE | STAGING HAPPY-PATH E2E PASS: `viralinmas_staging`, dedicated bot/allowlists, exact-one candidate, `Processed: 1`, exit `0`, pesan diterima, transaction approved, action completed, entitlement/audit PASS; bukan production verification atau universal exactly-once proof |
| B04 | Promo management | LOCAL COMPLETE | Backend lifecycle/reservation, frontend list/create/edit/lifecycle, promo code validation, request-state overlap hardening, dan final local browser smoke sudah PASS pada level lokal/non-production; automated promo tests PASS; TypeScript, ESLint, dan Next.js build PASS; production belum diverifikasi, belum dideploy, dan out of scope untuk checkpoint ini |
| B05 | Manual Sale / Manual Claim | LOCAL COMPLETE / WEB OWNER PARITY VERIFIED | OWNER-only Manual Sale (`/payment/manual-sales`) + Manual Claim create/redeem (`/payment/manual-claims`, `/[claim_code]`), deterministic replay, canonical transaction/outbox/finalizer, audit, promo-safe, stable request_id, 12 targeted + 248 payment regression + 2 real PostgreSQL concurrency tests PASS; frontend B13 implemented and validated (lint/build PASS); production belum diverifikasi / out of scope |
| B06 | Support actions | LOCAL COMPLETE / WEB OWNER PARITY VERIFIED | OWNER-only reply/close/reopen (`/payment/support`), audited Telegram outbox/worker, deterministic replay, stale/ambiguous delivery safety, explicit confirmations, reopen local/no-outbox, 32 targeted + 269 payment regression + 3 real PostgreSQL concurrency/claim tests PASS; frontend B13 complete and validated (lint/build PASS); Telegram live / production tetap belum diverifikasi |
| B07 | Rejoin/restore management | LOCAL COMPLETE / WEB OWNER PARITY VERIFIED | Rejoin / restore owner operations: backend service/API/real PostgreSQL harness sudah complete; frontend B13 (`/payment/rejoin`) pending/all requests, detail/readiness, blocker inspection, approve/reject, literal APPROVE confirmation, backend can_approve/blockers authoritative, double-submit guard; lint/build PASS; production out of scope |
| B08 | Package/channel lifecycle policy | DONE / LOCAL VERIFIED | Package/channel retire-reactivate V1; hard delete disabled (409); visible package usable-access guard; bound/inactive channel guards; shared PaymentChannel row locking; real PostgreSQL validation PASS. |
| B09 | Broadcast remaining parity | DONE | B09B DONE / MERGED (`5f26bac`); B09C DONE / MERGED; B09D DONE / MERGED / stable on main (implementation `c7c2d32`, main checkpoint `58a1717`) |
| B09B | Broadcast Audience Parity | DONE | Merged to main (`5f26bac`): pending audience, package audience, package/package_id invariant, idempotency hardening, PostgreSQL race handling, blocklist retry safety, isolated PostgreSQL migration rehearsal, Alembic exact supplied-connection proof, final Sol + Astra gates PASS |
| B09C | Broadcast Delivery Parity | DONE | VERIFIED: HTML-safe deterministic splitting (entity/tag atomic, attributed tags preserved, nested order correct), fail-closed pre-send validation (unsupported tags/entities/malformed ditolak sebelum Telegram call), oversized photo/video → media tanpa caption dengan `reply_markup=None`, lalu teks lengkap dengan `reply_markup` hanya pada bagian teks terakhir; short-caption media tetap mendukung `reply_markup`; 42 focused + 102 regression subset + 804 full backend (9 skipped) PASS; FE tsc/lint/build PASS; Sol targeted final re-review PASS; Telegram live/production BELUM |
| B09D | Broadcast Lifecycle / Ops | DONE / MERGED | Implementation `c7c2d32` — feat(broadcast): harden lifecycle operations; stable main checkpoint `58a1717` (fast-forward, no merge commit); `origin/main` push VERIFIED; code audit PASS, no fixes; senior final review PASS; safe cancel lifecycle / row locking; 35 targeted + 180 broadcast regression PASS (8 skipped); 2 real PostgreSQL lifecycle tests PASS (25 deselected, exit 0) against dedicated local test DB; Telegram live/production BELUM |
| B10 | Payment User Control Center consolidation | DONE | Implementation `51532c6` — frontend consolidation only; package-name mapping, entitlement empty state, Telegram Action/Audit preview with truthful count indicators, user-scoped navigation via `?user_id=` query params, Telegram Actions and Audit Logs pages accept valid user_id filtering; OWNER/ADMIN role behavior preserved; backend/API/DB/migrations untouched; TypeScript/lint/build/final review PASS; production belum diklaim |
| B11 | Payment regression + Telegram E2E | DONE / MERGED / E2E-STAGING VERIFIED / STABLE ON MAIN | Commits: implementation/tests `9ef15be` + staging hardening `94709e9` + stable main checkpoint `1b20b60` (fast-forward merged to main); retry/idempotency real PG verified (43 PG PASS); staging execution pack (62 PASS, staging subset 181 PASS, full backend 970 PASS / 10 foreign skips); local staging rehearsal on dedicated PG `viralinmas_b11_staging` preflight PASS; controlled staging reject PASS: dedicated staging bot & recipient, `Processed: 1`, Telegram recipient received, transaction rejected, action completed (`attempt_count = 1`, `completed_at` present, `last_error` absent), exactly-once audit proof (`reject.finalize` audit count = 1), entitlement zero (count = 0), verifier PASS, rerun/second verification owner-confirmed safe; production untouched/not deployed |
| B12 | PostgreSQL rehearsal/shared roundtrip | DONE / MERGED / PRODUCTION-SNAPSHOT REHEARSAL VERIFIED / STABLE ON MAIN | Commits `265a051` + `fbd52ee` + stable main checkpoint `e4fd44b`; synthetic PG rehearsal + import + roundtrip PASS; latest available canonical production backup 2026-09-14 (`VIRALINMAS-DOMAINESIA-BACKUP-2026-09-14.tar.gz`, SHA256 verified) restored into disposable local PostgreSQL (`viralinmas_b12_test`, port 55442), source revision `44e43b77a691` upgraded to head `a1b2c3d4e5f6`, alembic check clean, core row counts preserved (users: 668, vip_packages: 5, transactions: 161, transaction_items: 19, member_links: 379, manual_claims: 0, vip_entitlements: 344, broadcast_jobs: 0, promos: 2), schema/constraint/ORM read smoke PASS; live production untouched, deployment NOT performed |
| B13 | Payment Owner Operations Completion | DONE / MERGED / STABLE ON MAIN | Frontend only: Manual Sale (`/payment/manual-sales`), Manual Claim (`/payment/manual-claims`, `/[claim_code]`), Support Actions (`/payment/support reply/close/reopen`), Rejoin (`/payment/rejoin approval/rejection`); owner navigation updated; implementation `87391da`, stable main checkpoint `ea16461` (fast-forward merged to main); senior review PASS, micro-hardening PASS; 100 backend regression PASS (9 skipped), lint/build PASS; production out of scope |

| B14 | Payment Closeout Lifecycle | DONE / MERGED / STABLE ON MAIN | evidence: implementation bdb0519; stable main 6475e69; package/channel lifecycle V1; recovery Web parity; PostgreSQL locking validation; full backend 864 PASS / 10 skipped; B14 PG 13 PASS; frontend type/lint/build PASS; Sol + Astra PASS; no migration; production not verified |

## Functional parity

| ID | Domain | Status | Catatan |
|---|---|---|---|
| PAY-001 | Payment users/read management | DONE | Existing baseline |
| PAY-002 | Transaction list/detail | DONE | Existing baseline |
| PAY-003 | Transaction approve/reject queue | DONE | B01 |
| PAY-004 | Transaction approve/reject worker | DONE | B02 LOCAL PASS; automated tests + local safety smoke lulus; staging/production pending |
| PAY-005 | Transaction recovery/manual resolution | DONE / LOCAL VERIFIED | B03C+D pushed; B03E real PostgreSQL recovery safety/liveness LOCAL PASS; Telegram E2E/staging/production belum |
| PAY-006 | Package create/edit/visibility | DONE | Existing baseline |
| PAY-007 | Package safe retire/delete policy | DONE | retire/reactivate V1 only; hard delete disabled; PATCH is_visible blocked; reactivate validates usable access; LOCAL COMPLETE / VERIFIED |
| PAY-008 | Payment settings termasuk `main_caption` | DONE | Prior batch |
| PAY-009 | Membership revoke/restore | DONE | Existing baseline |
| PAY-010 | Blocklist | DONE | Existing baseline |
| PAY-011 | Talent management | DONE | Prior batch |
| PAY-012 | Promo management | LOCAL COMPLETE | Backend dan frontend sudah AUTOMATED TESTED / LOCAL BUILD PASS / LOCAL BROWSER SMOKE PASS; `is_active`, OWNER CRUD/lifecycle, audit, quota/reservation integrity, promo code validation, request-state overlap hardening, dan promo unlimited telah tercakup; production belum diverifikasi, belum dideploy, dan out of scope untuk checkpoint ini |
| PAY-013 | Manual sales/claims | LOCAL COMPLETE / WEB OWNER PARITY VERIFIED | B05 backend automated + disposable PostgreSQL PASS; B13 frontend Manual Sale & Claim implemented, OWNER-only, stable request_id, validation PASS; production belum diverifikasi |
| PAY-014 | Support read | DONE | Existing baseline |
| PAY-015 | Support reply/close/reopen | LOCAL COMPLETE / WEB OWNER PARITY VERIFIED | B06 API/domain/worker automated + disposable PostgreSQL PASS; B13 frontend reply/close/reopen complete with explicit confirmations; Telegram live/production belum diverifikasi |
| PAY-016 | Rejoin management | LOCAL COMPLETE / WEB OWNER PARITY VERIFIED | Backend service/API PASS; B13 frontend `/payment/rejoin` approve/reject, literal APPROVE confirmation, blocker inspection complete; production belum diverifikasi |
| PAY-017 | Channel management | DONE | retire/reactivate V1 only; hard delete disabled; bound/inactive channels blocked; identity mutation safety with row-level locking; LOCAL COMPLETE / VERIFIED |
| PAY-018 | Broadcast | DONE | B09B/B09C/B09D parity complete and merged to main (`5f26bac`/`76905ec`/`58a1717`); audit gates PASS; Telegram live/production belum diklaim |
| PAY-019 | Telegram action monitoring | DONE | Existing baseline |
| PAY-020 | Audit trail | DONE | Existing baseline |
| PAY-021 | Dangerous recovery tetap guarded | DONE / LOCAL VERIFIED | execution-disabled state does NOT create unsafe fallback; recovery fails closed; exact transaction items/package identity required; no fuzzy matching; retry cap/checkpoint rules enforced |
| PAY-022 | Broadcast Selective Parity Cleanup | DONE / MERGED / STABLE ON MAIN @ `b20f628` (P12) | Selective parity: NEW broadcast hanya `all_users`/`active_members` (422 untuk legacy NEW plan); historical `pending`/`package` tetap readable/dispatchable + snapshot usable tanpa rewrite; tanpa migration (head `1e2f3a4b5c6d`); disposable PG 18.4 proof (fresh upgrade, single head, alembic check, 12 checks) + B09B PG 27 PASS; PAY-022 31 + parity 32 + hardening 31 + recovery 19 PASS; full backend 1328/17; frontend lint/tsc/build PASS; browser QA 6/6; production-only gates: production payment-provider/live callback verification (provider canonical belum dibuktikan), deployment, production migration verification |
| PAY-023 | Broadcast Channel/Group Strict-Green Parity | DONE / MERGED / STABLE ON MAIN @ `99fb560` / LOCAL VERIFIED / NOT PRODUCTION VERIFIED (P14A) | NEW audience menambah `channel_group`; canonical backend strict-green untuk discovery/planning/every worker attempt; existing registry sources only; user/chat exactly-one recipient + JSONB snapshot + fingerprint; migration `2f4a6c8e0b1d` linear; 111 targeted + full backend 1349/17; frontend lint/tsc/build; disposable PG18 fresh/old-head/roundtrip/check; isolated browser desktop/tablet/mobile PASS. No production/deploy/live Telegram verification. |

#### PAY-022 — Broadcast Selective Parity Cleanup (historical baseline)

- **Status:** DONE / MERGED / STABLE ON MAIN @ `b20f628` (P12). Kontrak write
  audience bagian ini adalah baseline historis yang diperluas owner melalui PAY-023.
- **NEW Broadcast WEB audiences:** hanya `Semua User Bot` (`all_users`) dan `Semua
  User / Member VIP` (`active_members`). Audience legacy `pending` dan `package`
  ditolak (422) untuk NEW broadcast sejak P12.
- **Legacy compatibility pada checkpoint P12:** historical broadcast jobs
  `pending`/`package` readable dan saat itu dispatchable, recipient snapshot lama
  usable; tidak ada delete/rewrite historical data. PAY-023 mempertahankan read
  compatibility tetapi menutup dispatch fresh legacy plan yang belum pernah diminta.
- **Future write-contract:** new plan reject `pending` dan `package`; historical
  read tetap menerima nilai lama.
- **Channel / Grup Broadcast:** keputusan P12 untuk Telegram-only telah
  **disupersede secara eksplisit** oleh owner pada P14A/PAY-023; lihat section berikut.
- **Test ke Saya:** tetap Telegram Bot-only. Jangan membuat Telegram OWNER ↔
  AdminUser mapping hanya demi fitur ini.
- **Premium / Custom Emoji:** tetap Telegram-native. Telegram Bot dapat menangkap
  entity / `custom_emoji_id` langsung; WEB tidak perlu memaksa owner menulis
  tg-emoji HTML/ID manual; full premium emoji parity tidak diperlukan sekarang.
- **Timing:** selesai pada level development (P12 / DONE / LOCAL VERIFIED). Production
  masih NOT DEPLOYED / NOT VERIFIED.
- **Parity principle:** **Selective parity, bukan full UI parity.** WEB tidak harus
  100% menyalin Telegram Admin Bot; fitur Telegram-native boleh tetap hanya tersedia
  di Telegram Bot.

#### PAY-023 — Broadcast Channel/Group Strict-Green Parity

- **Status:** DONE / MERGED / STABLE ON MAIN @ `99fb560`; LOCAL VERIFIED /
  NOT PRODUCTION VERIFIED.
- **NEW write audiences:** `all_users`, `active_members`, `channel_group`.
  `pending`/`package` tetap readable sebagai legacy, tetapi fresh legacy planned
  job tanpa `execution_requested_at` ditolak saat dispatch; historical already
  dispatched tetap aman.
- **Strict-green canonical:** reachable + valid ID + group/supergroup/channel;
  bot administrator/creator; invite + promote; channel juga creator atau post.
  Rule backend yang sama digunakan discovery, planning, dan worker sebelum setiap
  attempt/retry. Frontend bukan authority.
- **Source:** existing `payment_channels` dan mapping `vip_packages`; inactive
  channel tidak dipakai untuk planning baru; hasil dideduplikasi berdasarkan
  Telegram `chat_id`; tidak ada registry kedua.
- **Storage/migration:** recipient exactly-one user/chat, per-job uniqueness,
  immutable JSONB target snapshot, sorted/deduplicated target fingerprint;
  Alembic single linear head `2f4a6c8e0b1d` dari `1e2f3a4b5c6d`.
- **Safety:** planning re-verifies dan fail atomic tanpa send; worker re-verifies
  live sebelum tiap attempt/retry; sender/multipart/429/ambiguity semantics lama
  dipakai kembali. `Test ke Saya` dan premium/custom emoji tetap Telegram-only.
- **Evidence:** targeted 111 PASS; full backend **1349 passed / 17 skipped**;
  frontend lint/tsc/build PASS; disposable PostgreSQL 18.4 fresh upgrade,
  old-head upgrade/backfill, storage invariant, fail-closed downgrade, clean
  downgrade/upgrade roundtrip, single head, dan `alembic check` PASS; isolated
  browser desktop/tablet/mobile PASS, no overflow/console error.
- **Boundary:** no production, deploy, live Telegram, `.env`, secret, Media, atau
  Menfess access/change.

### Exit criteria Payment phase

- [x] Operasi owner penting tidak lagi membutuhkan panel Telegram lama.
- [x] No fuzzy package matching in financial/access finalization.
- [x] Retry/idempotency locally tested.
- [x] Promo/manual/support/rejoin memiliki Web parity.
- [x] Failure recovery terdokumentasi dan diuji lokal.
- [x] Package/channel lifecycle safe locally.
- [x] Local regression passed.
- [x] Canonical local docs/checklist synchronized.

Operational gates:
- [x] Operational transaction approve/reject E2E closeout — controlled B11 staging reject PASS (`1b20b60`).
- [x] Operational database migration rehearsal closeout — B12 production snapshot rehearsal PASS (`e4fd44b`).

Status exit criteria:
- Payment owner-control-plane implementation and operational rehearsal phase (B11 + B12) is complete and stable on main. Actual production deployment/verification remains separate and is not claimed.

---

# D. Auth & Roles

| ID | Item | Status | Catatan |
|---|---|---|---|
| AUTH-001 | DEV owner username/password dari environment | DONE | Local development |
| AUTH-002 | DEV seed menolak production mode | DONE | Safety baseline |
| AUTH-003 | Production owner login verified email + password | PLANNED | Sebelum VPS production |
| AUTH-004 | Owner email verification | PLANNED | Production |
| AUTH-005 | Admin pending/invitation state | PLANNED | Production auth phase |
| AUTH-006 | Penambahan admin memerlukan owner approval | PLANNED | Approval via owner email |
| AUTH-007 | Admin verify email + set password | PLANNED | Activation |
| AUTH-008 | Granular admin permissions | PLANNED | Setelah baseline OWNER/ADMIN |
| AUTH-009 | Login rate limiting | PLANNED | Production hardening |
| AUTH-010 | Sensitive-action re-auth | PLANNED | High-risk operation |
| AUTH-011 | Customer Telegram passwordless identity | PLANNED | Commerce phase |

---

# E. Penguatan Operasional & Monitor Bot

| ID | Item | Status | Catatan |
|---|---|---|---|
| OPS-001 | Unified health/heartbeat model | DONE / MERGED / STABLE ON MAIN | HealthComponent upsert + bot heartbeat integration + summary API; service 34 PASS; stable main commit `36eea63` |
| OPS-002 | Alert severity model | DONE / MERGED / POSTGRESQL VERIFIED / STABLE ON MAIN | INFO/WARNING/CRITICAL; fingerprint dedupe partial unique index; two-session race -> exactly one active alert on real PG; stable main commit `36eea63` |
| OPS-003 | Incident model | DONE / MERGED / STABLE ON MAIN | open/ack/resolved incl. explicit OPEN->RESOLVED, idempotent, no silent reopen, OWNER-only + audit; stable main commit `36eea63` |
| OPS-004 | Automated PostgreSQL backup | DONE / MERGED / POSTGRESQL VERIFIED / STABLE ON MAIN | commits `b6498f3` + `00d1afd`; migration `b7c4d1e9f2a3`; pg_dump custom-format CLI (dry-run default); SHA256 + credential-free manifest; exact configured/connected source identity guard; retention memakai timestamp canonical UTC dari backup key dan irisan seluruh rule aktif, tidak bergantung filesystem mtime, malformed timestamp fail-closed, hanya menghapus triplet managed lengkap; production-like source serta output di dalam repo ditolak; production scheduler/cron NOT DEPLOYED |
| OPS-005 | Off-server backup | FOUNDATION DONE / MERGED / STABLE ON MAIN — REAL CLOUD INTEGRATION PENDING | FilesystemBackupProvider roundtrip upload/verify; delete refuses unmanaged keys; real Google Drive/cloud connector not implemented |
| OPS-006 | Restore drill | DONE / MERGED / POSTGRESQL VERIFIED / STABLE ON MAIN | isolated pg_restore drill: source disposable 55447 `viralinmas_ops_backup_test` dan target disposable terpisah 55448 `viralinmas_ops_restore_test`; checksum -> exact identity guard (incl. connected-identity proof, loopback alias normalization, empty target URL refused) -> reset -> pg_restore -> Alembic/row/ORM invariants; failure/success checkpoint persisted dan `restore_tested_at` hanya saat PASS; Docker optional, local PostgreSQL 18.4 binaries proven in P14; drill proven 2x; corrupt dump + data-bearing downgrade fail-closed |
| OPS-007 | Queue failure/dead-letter SOP | DONE / MERGED / STABLE ON MAIN | `672cc50` (+`d46ca8f`); read-only QueueHealthSummary over telegram_actions/broadcast_jobs/expiry_notifications; ambiguous delivery evidence (delivery_started_at/delivery_checkpoint) excluded from retryable and escalated CRITICAL — never auto retried; fingerprints `queue:<q>:failed`/`:stale`; runbook docs/runbooks/QUEUE_FAILURE_RECOVERY.md |
| OPS-008 | Disk/memory/process monitoring | DONE / MERGED / STABLE ON MAIN | `672cc50`; stdlib-only (shutil.disk_usage + /proc/meminfo/GlobalMemoryStatusEx, no psutil/shell); pid excluded from payloads; thresholds validated 0<warning<critical<=100; alert lifecycle bad->dedupe, healthy->resolve same fingerprint only |
| OPS-009 | TLS/domain expiry monitoring | DONE / MERGED / STABLE ON MAIN | `672cc50`; stdlib ssl probe with verification ENABLED; configured domains only via OPS_TLS_DOMAINS (no arbitrary-host API, SSRF-safe); warning/critical days validated 0<critical<warning; network failure -> unhealthy + deduped alert; automated suite never touches public internet |
| OPS-010 | Release/version monitoring | DONE / MERGED / STABLE ON MAIN | `672cc50`; APP_RELEASE_SHA/VERSION vs APP_RUNNING_*; DB revision dari alembic_version vs head dari migration metadata (no Git executable); healthy/degraded/unhealthy mapping; fingerprint release:web:drift |
| MON-001 | Monitor Bot skeleton | DONE / MERGED / STABLE ON MAIN | `5753b9e`; config fail-closed `MONITOR_BOT_*` (token namespace sendiri), transport injectable (`TelegramMonitorTransport`), runner `scripts/run_monitor_bot.py` (`--once`, `--dry-run`, loop bersih, fail fast); targeted 69 PASS, PG proof 4 PASS, full backend 1166 PASS / 16 skipped |
| MON-002 | `/status` | DONE / MERGED / STABLE ON MAIN | `5753b9e`; ringkasan overall/components/alert/incident/queue/backup/release dari existing services; credential-free; covered di `test_monitor_bot.py` |
| MON-003 | `/bots` | DONE / MERGED / STABLE ON MAIN | `5753b9e`; reuse bot registry `list_bots`/`effective_bot_status`/`monitoring_summary`; covered di `test_monitor_bot.py` |
| MON-004 | `/alerts` | DONE / MERGED / STABLE ON MAIN | `5753b9e`; CRITICAL-first ordering + pagination `page_size`; covered di `test_monitor_bot.py` |
| MON-005 | `/queues` | DONE / MERGED / STABLE ON MAIN | `5753b9e`; reuse Phase 2C `collect_queue_metrics`; read-only, tanpa retry; covered di `test_monitor_bot.py` |
| MON-006 | `/backups` | DONE / MERGED / STABLE ON MAIN | `5753b9e`; reuse `list_backups`/`backup_to_data` fields (credential/path-free); covered di `test_monitor_bot.py` |
| MON-007 | `/incidents` | DONE / MERGED / STABLE ON MAIN | `5753b9e`; open/ack list via `list_incidents`; covered di `test_monitor_bot.py` |
| MON-008 | Critical Telegram notification | DONE / MERGED / STABLE ON MAIN | `5753b9e`; dedupe durable `monitor_alert_deliveries` (migration `f3a7c9e1b5d2`): SENT restart-safe tidak dikirim ulang, FAILED/AMBIGUOUS backoff, recovery tanpa flood; fake transport only, no live call; PG proof 4 PASS |
| MON-009 | Alert acknowledgement | DONE / MERGED / STABLE ON MAIN | `5753b9e`; `/ack alert <id>` + `/ack incident <nomor>` reuse existing acknowledgement service (idempotent, audited atas AdminUser mapped, stale-mapping deny); covered di `test_monitor_bot.py` |
| MON-010 | Remote destructive controls | DEFERRED | Tidak ada di V1 |

---

# F. Website Publik / Storefront

| ID | Item | Status | Catatan |
|---|---|---|---|
| PUB-001 | Public information architecture | DONE (P01, belum merge) | PUBLIC `/`, `/products`, `/products/[slug]` vs AUTH `/login` vs ADMIN `/admin/*` + redirect legacy eksplisit |
| PUB-002 | Brand/home page | DONE (P01, belum merge) | SaaS style, tanpa klaim unsupported; browser QA desktop+mobile PASS |
| PUB-003 | Product catalog | DONE (P01, belum merge) | Data-driven: `GET /api/v1/catalog/products` + index/detail; 7 tes baru PASS |
| PUB-004 | Payment Bot product page | DONE (P01, belum merge) | `/products/payment-bot` data-driven (plans/capabilities/offers); order via Telegram, tanpa checkout palsu |
| PUB-005 | Plan/capability comparison | BLOCKED | Final plan/capability decision |
| PUB-006 | Rental offer presentation | DONE / MERGED / STABLE ON MAIN @ `92f3cae` | Hierarchy PRODUCT → PLAN → OFFER diperjelas; explainer Rental + `duration_days` kondisional; tanpa harga karangan/checkout |
| PUB-007 | Source purchase presentation | DONE / MERGED / STABLE ON MAIN @ `92f3cae` | Explainer Beli Source sebagai opsi kepemilikan; tanpa licensing terms baru; regression 5 PASS + browser QA 23/23 |
| PUB-008 | Demo mode | DONE / MERGED / STABLE ON MAIN @ `330ce3b` | `/demo` frontend-only synthetic: stat cards + transaksi + paket dummy, filter local-UI-only; nav/footer Demo + CTA payment-bot; tanpa admin API/mutation/login/DB/Telegram/gateway/secret; regression 4 PASS + browser QA 25/25 |
| PUB-009 | Public docs | DONE / MERGED / STABLE ON MAIN @ `cac2880` | `/docs` statis: mulai, katalog Product → Plan → Capability → Offer, Rental vs Source sebagai opsi, demo simulasi, order via Telegram; tanpa harga/licensing/internal/secret; regression + browser QA PASS |
| PUB-010 | FAQ | DONE / MERGED / STABLE ON MAIN @ `cac2880` | `/faq` 6 kategori (Umum, Produk & Plan, Rental, Beli Source, Demo, Pemesanan); hal belum final → "dikonfirmasi admin"; tanpa refund/SLA/legal karangan; regression 8 PASS + browser QA 35/35 |
| PUB-011 | Privacy/terms/legal | PLANNED | Sebelum public commerce |
| PUB-012 | Responsive/mobile QA | DONE / LOCAL VERIFIED (P09) | Public pages |

---

# G. Commerce & Portal Customer

| ID | Item | Status | Catatan |
|---|---|---|---|
| COM-001 | Customer domain terpisah | DONE / LOCAL VERIFIED (P03, belum merge) | Tabel/model `customers` terpisah dari Payment Bot `users`; `telegram_user_id` BigInteger unik sebagai identitas stabil; migration `1ba8446c8519`; read service + admin API + UI read-only; tanpa login/checkout/order |
| COM-002 | Product | DONE / LOCAL VERIFIED (P02, belum merge) | Definisi produk + admin CRUD/lifecycle OWNER via `/api/v1/catalog/manage` + `/admin/products` |
| COM-003 | ProductPlan | DONE / LOCAL VERIFIED (P02, belum merge) | Capability-based + admin CRUD/sort/lifecycle via manage API + `/admin/products/[slug]`, `/admin/plans` |
| COM-004 | Capability | DONE / LOCAL VERIFIED (P02, belum merge) | Stable feature ID (immutable key) + registry + plan assignment idempotent via manage API/UI |
| COM-005 | ProductOffer | DONE / LOCAL VERIFIED (P02, belum merge) | RENTAL / SOURCE + admin CRUD/lifecycle via manage API/UI; tanpa pricing (model tidak punya harga) |
| COM-006 | Order/OrderItem | DONE / MERGED / STABLE ON MAIN @ `516532a` | `commerce_orders` + `commerce_order_items` terpisah dari Payment Bot; quote snapshot immutable; integer IDR server-side; state machine DRAFT→AWAITING_PAYMENT/CANCELLED (tanpa PAID manual); idempotency request_id race-safe; migration `267bc76815de`; admin API/UI; 13 tes baru + PG proof 14/14 |
| COM-007 | Payment abstraction | DONE / MERGED / STABLE ON MAIN @ `d9cfd49` | Provider-neutral `CommercePayment` + Protocol/DTO/registry/service; read-only admin API/UI; tanpa PAID manual/gateway/webhook. Disposable PG proof (migration cycle, constraints, concurrency race, FK boundary) + browser QA 73/73 PASS |
| COM-008 | Payment gateway adapter | BLOCKED | Kandidat produksi: GoPay / GoPay Merchant (hanya jika akses API programmatik tersedia — final path/akses wajib diverifikasi); kandidat sandbox/dev: KlikQRIS; integrasi DILARANG sampai finalisasi provider; adapter wajib provider-neutral |
| COM-009 | Webhook signature/idempotency | PLANNED | Mandatory |
| COM-010 | Purchase | PLANNED | Source sale |
| COM-011 | License/delivery entitlement | PLANNED | Version/support policy |
| COM-012 | Subscription | PLANNED | Rental |
| COM-013 | Customer Telegram login request | PLANNED | Short-lived/single-use |
| COM-014 | Customer session | PLANNED | HttpOnly/SameSite |
| COM-015 | `/app` dashboard | PLANNED | Customer |
| COM-016 | Order/payment history | PLANNED | Customer |
| COM-017 | Purchase/download | PLANNED | Customer |
| COM-018 | Subscription view | PLANNED | Customer |
| COM-019 | Customer support | PLANNED | Portal |
| COM-020 | Refund/cancel/expire lifecycle | PLANNED | State machine |

---

# H. Rental / Fleet Bot

| ID | Item | Status | Catatan |
|---|---|---|---|
| RENT-001 | BotDefinition / release model | DONE / MERGED / STABLE ON MAIN @ `04268b2` | Runtime metadata; corrected baseline: 1273 passed / 17 skipped with explicit test environment; prior difference was missing `DATABASE_URL`, not a P10 regression |
| RENT-002 | BotInstance | DONE / MERGED / STABLE ON MAIN @ `656ec75` | Customer/internal control-plane metadata; immutable key; Definition + optional matching Release; active/inactive; OWNER mutation / ADMIN read; migration `1e2f3a4b5c6d`; PG proof + regression + browser QA PASS; tanpa runtime/provisioning/token/secret |
| RENT-003 | Version/release tracking | PLANNED / PAUSED BY OWNER PRIORITY | Upgrade safety |
| RENT-004 | Isolated instance provisioning | PLANNED / PAUSED BY OWNER PRIORITY | Preferred V1 |
| RENT-005 | Secure bot-token intake | PLANNED / PAUSED BY OWNER PRIORITY | Tidak plaintext setelah save |
| RENT-006 | Customer-safe configuration UI | PLANNED / PAUSED BY OWNER PRIORITY | Capability-driven |
| RENT-007 | Runtime start/stop/status | PLANNED | Guarded |
| RENT-008 | Subscription expiry/suspension | PLANNED | Automated state |
| RENT-009 | Fleet health integration | PLANNED | Monitor Bot |
| RENT-010 | First rental product: Payment Bot | PLANNED | Setelah foundation siap |

---

# I. Source Sale

| ID | Item | Status | Catatan |
|---|---|---|---|
| SRC-001 | Sanitized release artifact process | PLANNED | No internal secret |
| SRC-002 | Release/version metadata | PLANNED | Auditable |
| SRC-003 | Source Purchase entity | PLANNED | Commerce |
| SRC-004 | License model | BLOCKED | Terms belum diputuskan |
| SRC-005 | Download entitlement | PLANNED | Controlled delivery |
| SRC-006 | Re-download policy | BLOCKED | Owner decision |
| SRC-007 | Support/update entitlement | BLOCKED | Owner decision |
| SRC-008 | Artifact checksum | PLANNED | Integrity |

---

# J. Media Bot

| ID | Item | Status | Catatan |
|---|---|---|---|
| MEDIA-001 | Audit source Media Bot | VERIFY | Local workspace audit menemukan repo/source aktif, database/backups ignored, dan 4 file untracked; detailed product/integration audit masih diperlukan |
| MEDIA-002 | PRD khusus Media Bot | PLANNED | Setelah audit |
| MEDIA-003 | Deep-link media | PLANNED | Confirm from source |
| MEDIA-004 | Force subscribe | PLANNED | Confirm from source |
| MEDIA-005 | Channel management | PLANNED | Public/private |
| MEDIA-006 | Media/category CRUD | PLANNED | Confirm model |
| MEDIA-007 | Staged upload | PLANNED | Confirm flow |
| MEDIA-008 | Auto-post | PLANNED | Scheduler |
| MEDIA-009 | Caption/default caption | PLANNED | Management |
| MEDIA-010 | Broadcast | PLANNED | Management |
| MEDIA-011 | Auto-delete scheduler | PLANNED | Confirm behavior |
| MEDIA-012 | Activity log/statistics | PLANNED | Observability |
| MEDIA-013 | Platform commerce integration | PLANNED | Bila dikomersialkan |

---

# K. Menfess Bot

| ID | Item | Status | Catatan |
|---|---|---|---|
| MEN-001 | Dedicated Menfess PRD | PLANNED | Repo baseline M00 ada; M01A masih local WIP; PRD tetap diperlukan sebelum perluasan produk |
| MEN-002 | Submission lifecycle | BLOCKED | Menunggu PRD |
| MEN-003 | Moderation | BLOCKED | Menunggu PRD |
| MEN-004 | Anti-spam/rate limit | BLOCKED | Menunggu PRD |
| MEN-005 | Privacy/anonymity policy | BLOCKED | Owner decision |
| MEN-006 | Token/credit/payment model | BLOCKED | Owner decision |
| MEN-007 | Delivery/channel behavior | BLOCKED | Menunggu PRD |
| MEN-008 | Admin controls | BLOCKED | Menunggu PRD |
| MEN-009 | Analytics | BLOCKED | Menunggu PRD |

---

# L. Keputusan Terbuka

- [ ] Nama plan final.
- [ ] Capability per plan.
- [ ] Pricing.
- [ ] Durasi rental.
- [ ] Source license terms.
- [ ] Source update/support duration.
- [ ] Payment gateway/provider (kandidat produksi: GoPay / GoPay Merchant bila akses API programmatik tersedia; kandidat sandbox/dev: KlikQRIS; final path/akses wajib diverifikasi; adapter wajib provider-neutral; integrasi dilarang sampai finalisasi).
- [ ] Refund/cancellation policy.
- [ ] Bot token onboarding UX.
- [ ] Model isolation rental setelah prototype pertama.
- [ ] Final legal/privacy/terms.
- [ ] Audit source Media Bot.
- [ ] PRD Menfess detail.

---

# M. Current Portfolio Checkpoint

**Latest portfolio checkpoint:** `P14A / PAY-023` — **DONE / MERGED / STABLE ON
MAIN @ `99fb560` / LOCAL VERIFIED / NOT PRODUCTION VERIFIED**.
Evidence PAY-023: targeted **111 passed**; full backend **1349 passed / 17 skipped**;
frontend lint / `tsc --noEmit` / build PASS (38 route); disposable PostgreSQL 18.4
port 55491 fresh/old-head/roundtrip/check PASS dan telah dihapus; browser QA
isolated desktop + 768x1024 + 390x844 PASS, no horizontal overflow/console error.
Production, deployment, secret, atau live Telegram tidak disentuh.

**Latest completed Web checkpoint:** `P13 — PAYMENT WEB FINAL DEVELOPMENT
CLOSEOUT` (**DONE / LOCAL VERIFIED**, implementation checkpoint `7f53ae1`;
current documentation HEAD `310a94f`). Roadmap non-Payment tidak ditutup.
Payment reference terbaru yang diverifikasi lokal: `payment-bot` main @
`27fde24`, bukan commit Web.
Evidence P13: stale-head audit — current-head assertions (`test_operations_postgres.py`, `test_monitor_bot_postgres.py`, `test_backup_postgres.py`) kini derive head dari metadata migrasi Alembic (future-head-rot-proof); referensi historis dipertahankan (`Revises:` di `1ba8446c8519`, fixture SQLite `test_monitor_bot.py`, changelog/audit historis, konstanta `B09B_REVISION`); `docs/architecture/DATABASE.md` direkonsiliasi (development head `1e2f3a4b5c6d` dengan tegasan graph/source head ≠ production database revision, production NOT VERIFIED; NEW WRITE CONTRACT `all_users`/`active_members` dipisah dari LEGACY READ COMPATIBILITY `pending`/`package` historis).
Gated PostgreSQL suites di PG 18.4 disposable lokal (dedicated clusters :55446/:55432/:55443/:55442/:55444, tanpa Docker, cluster owner :5432 tidak disentuh, semua dihapus setelah proof): Operations **11**, B03E **9**, B04H **1**, B05 **2**, B06 **3**, B07 **15**, B03F **16**, B09B PG **27** + migration rehearsal **15**, B11 **42/43** (1 failed: assertion artifact Docker), B12 **10**, B14 **13**, Commerce PG **1**. Backup/restore pada P13 masih tercatat blocked karena harness lama memaksa `docker:CONTAINER`; P14 memperbaiki default harness agar `pg_dump`/`pg_restore` lokal dapat dipakai dengan Docker tetap opt-in, lalu membuktikan backup/restore **3 passed** pada PG 18.4 disposable. Guard tidak dilemahkan.
Full backend **1328 passed / 17 skipped**, 0 collection error (`APP_ENV=test`, sqlite in-memory, env eksplisit); frontend lint / `tsc --noEmit` / build PASS (38 route; :3000 dicek tidak aktif, owner server :8000 dan :20128 tidak disentuh); payment final static audit **NONE** (tidak ada TODO/FIXME blocker, fake button, RBAC gap, hard-delete bypass, secret leak, migration/model drift).
Final automated browser smoke **39/39 PASS** (Edge headless, harness di luar repo dan dihapus; stack QA isolated: backend :8001, frontend :3100, DB disposable `viralinmas_qa13_test` + seed sintetis + legacy job `pending`/`package#5`): OWNER desktop 1440x900 + mobile 390x844 dan ADMIN desktop + mobile; label `Pending (legacy)` / `Package (legacy) #5` readable; OWNER-only routes di-redirect untuk ADMIN; 0 horizontal overflow; 0 console/runtime error tidak terduga.
**Terakhir stable di main:** `P12 / PAY-022 — PAYMENT WEB FINALIZATION / LATEST PAYMENT PARITY V2` (**DONE / MERGED / STABLE ON MAIN @ `b20f628`**). Evidence historis P12: disposable PostgreSQL 18.4 `127.0.0.1:55480` / `viralinmas_pay022_test` (cluster owner 5432 tidak disentuh, dihapus setelah proof): fresh `alembic upgrade head` → single head `1e2f3a4b5c6d`, `alembic check` clean, PAY-022 end-to-end 12 checks PASS, B09B PG **27 PASS**; tests PAY-022 **31** + broadcast parity **32** + hardening **31** + recovery **19** PASS; full backend **1328 passed / 17 skipped**; frontend lint / `tsc --noEmit` / build PASS (38 route); browser QA OWNER+ADMIN × 1440x900 / 768x1024 / 390x844 **6/6 PASS**.
Recovery audit Payment `93281f3` ("fix(payment): repair recovery VIP group mapping"): fix `cursor` bug pada `services/recovery_service.py::_current_vip_group_ids()` milik payment-bot; WEB tidak terdampak dan tidak memerlukan source change; tidak ada Telegram recovery scan yang disalin ke WEB.
Catatan P12 bahwa Channel/Grup Telegram-only telah disupersede PAY-023. Yang tetap
Telegram-only adalah Test ke Saya dan premium/custom emoji capture.
**Active P14 — PAYMENT WEB PRODUCTION READINESS PREPARATION:** **LOCAL AUDIT /
NON-PRODUCTION ONLY** pada branch `chore/payment-production-readiness-v2`, base
`41c8a7b`. Backup/restore portability fixed and locally verified; runbook now
documents owner authorization, backup-before-migration, revision inspection,
process map, health, and rollback. Production DB, deployment, provider/live
callback, live Telegram/payment, and secret verification remain blocked or
unverified.
**Portfolio items (not active):** RENT-003..006 **PLANNED / PAUSED BY OWNER
PRIORITY**; Media/Menfess (MEDIA-\*, MEN-\*) **PAUSED**; PUB-005 menunggu
keputusan owner; COM-008 **BLOCKED** / COM-009 **PLANNED**. Production tetap
NOT DEPLOYED / NOT VERIFIED. Tidak ada NEXT coding/production batch sampai
owner memberi instruksi.
**Sebelumnya:** `WEB CONTROL PLANE MILESTONE CLOSEOUT`
(**DEVELOPMENT MILESTONE COMPLETE / MERGED / STABLE ON MAIN**: `aee44c0` + `8884908`).
Scope yang diaudit: Payment Web + Phase 2A + Phase 2B + Phase 2C + Monitor Bot V1.
Evidence: full backend **1173 passed / 16 gated skips / 0 failed**;
Alembic single head `f3a7c9e1b5d2`; `alembic check` clean; fresh-upgrade dan old-head (`a1b2c3d4e5f6`) → head keduanya PASS.
PostgreSQL disposable proofs diulang: ops **7 PASS** (55446), monitor **4 PASS** (55446),
backup+restore drill **3 PASS** (55447→55448), B12 roundtrip **10 PASS** (55442),
B11 payment **36 PASS** + retry/idempotency **7 PASS** (55443).
Frontend: eslint / `tsc --noEmit` / `next build` (30 route) PASS.
2 blocker terisolasi diperbaiki: stale Alembic head assertion di B12 roundtrip test DAN di B09B migration rehearsal;
keduanya kini menurunkan head dari metadata migrasi Alembic (`HEAD_REVISION`) alih-alih hardcode.
B09B diremediasi dan diverifikasi di disposable PostgreSQL 16.15 (`127.0.0.1:55449`, `viralinmas_b09b_test`):
**B09B migration rehearsal 15 PASS** (sebelumnya 3 failed / 12 passed), **B09B PG 27 PASS**, **B09B guard unit 184 PASS**.
Temuan yang dibuktikan lalu diasersi: downgrade lintas revisi TIDAK atomik (`transaction_per_migration=True`) —
downgrade dari head ke `b04f1a2c3d4e` sudah menghapus tabel Phase 2B/2A/MON sebelum guard B09B menolak di revisi `a1b2c3d4e5f6`,
sementara schema dan data milik step B09B tetap utuh. Dicatat di `docs/architecture/DEPLOYMENT.md`.
Kontradiksi docs di `docs/project/MIGRATION_PARITY.md` (B11 `IN PROGRESS`, B12 `MERGE PENDING`) diperbaiki.
**Production verification/deployment TIDAK diklaim**; tidak ada Telegram live; tidak ada Git mutation.
CHANGELOG belum diubah (repo rule: hanya milestone stable/merged).

**Sebelumnya:** `Monitor Bot V1 (MON-001..MON-009)` (**DONE / MERGED / STABLE ON MAIN**: `5753b9e`):
MON-001 skeleton (config fail-closed, transport injectable, runner + `--once`/`--dry-run`) + MON-002..007
read commands di atas existing services + MON-008 durable notification dedupe
(migration `f3a7c9e1b5d2`) + MON-009 audited `/ack` + stale-mapping deny (final review); MON-010 DEFERRED.
Evidence: targeted 69 PASS; PG proof 4 PASS (disposable `viralinmas_ops_test:55446`);
combined ops/backup/monitor 231 PASS; PG ops+monitor 11 PASS; backup PG 3 PASS;
full backend 1166 PASS / 16 skipped / 0 failed; `alembic check` clean;
no Telegram live; production untouched.
Phase 2C (`672cc50` + `d46ca8f`) tetap DONE / MERGED / STABLE ON MAIN — detail evidence ada di CHANGELOG
(monitoring 46 PASS; combined 162 PASS; full backend 1104 PASS / 15 skips; no new migration; no Telegram live).

Status ringkas batch sebelumnya (detail evidence ada di Git history / audit / CHANGELOG):

- Payment Web closeout (B03–B14, termasuk B11 E2E-staging verified dan B12
  production-snapshot rehearsal): **DONE / MERGED / STABLE ON MAIN**;
  production verification dan deployment tetap **BELUM** (checkpoint terpisah);
- B09 broadcast parity/lifecycle (B09B/B09C/B09D) dan B10 user control center:
  **DONE / MERGED / STABLE ON MAIN**;
- Phase 2A Ops Foundation: **DONE / MERGED / STABLE ON MAIN** (`36eea63`,
  migration `a3f6c9b2d5e8`);
- Phase 2B Backup + Restore: **DONE / MERGED / STABLE ON MAIN**
  (`b6498f3` + `00d1afd`, migration `b7c4d1e9f2a3`); real cloud off-server
  connector dan production scheduler/cron rollout **BELUM**;
- WEB MILESTONE CLOSEOUT: **DEVELOPMENT MILESTONE COMPLETE / MERGED / STABLE ON MAIN**
  (`aee44c0` + `8884908`; MON-010 tetap DEFERRED);
- Active development focus: **P14 / Payment WEB Production Readiness
  Preparation**; PAY-023 is **DONE / MERGED / STABLE ON MAIN @ `99fb560` /
  LOCAL VERIFIED / NOT PRODUCTION VERIFIED**.
- Planned portfolio work remains recorded above; it is not an active batch.

**Fresh-PC local setup: LOCAL PASS**, dikonfirmasi owner 2026-09-11:
PostgreSQL lokal + `viralinmas_dev`, Alembic head + seed DEV owner,
backend/frontend run, DEV login berhasil. Panduan: `docs/tools-owner/START_HERE.md`.

Workflow: GPT Chat menjadi Technical Lead; owner menentukan Agent/model per
batch; commit/push tetap checkpoint owner. Final
[audit B03F](../audits/BATCH_03F_TELEGRAM_STAGING_READINESS_AUDIT.md) mencatat
staging happy-path E2E PASS. Production verification tetap **BELUM**.

**Next checkpoint:** await owner instruction. Production verification dan
deployment tetap checkpoint terpisah dan tidak diotorisasi oleh dokumen ini.

---

# N. Aturan Update Checklist per Batch

Setelah setiap batch:

1. Ubah status batch hanya sesuai level verifikasi nyata.
2. Jangan menulis `DONE` jika hanya selesai coding tetapi belum diuji pada level
   yang disyaratkan.
3. Catat test yang benar-benar dijalankan serta gap/failure yang ditemukan.
4. Update `docs/CURRENT_TASK.md` bila active task, scope, evidence, atau status
   berubah.
5. Update checklist ini hanya bila status implementasi portfolio berubah.
6. Update root CHANGELOG hanya untuk milestone stable/merged.
7. Update README hanya bila onboarding, project map, cara menjalankan, atau
   canonical links berubah.
8. Update architecture/PRD hanya bila contract atau architecture berubah.
9. Buat audit/report hanya untuk task audit/review atau evidence khusus.
10. Jalankan review diff dan `git diff --check` sebelum checkpoint.
11. Git staging, commit, push, dan merge tetap owner-only serta memerlukan
    checkpoint eksplisit. AI tidak melakukan Git mutation tanpa exact owner
    instruction.
