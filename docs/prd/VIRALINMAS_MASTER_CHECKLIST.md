# VIRALINMAS MASTER CHECKLIST

**Versi acuan PRD:** 3.0
**Status:** AKTIF — LIVING CHECKLIST
**Terakhir diperbarui:** 17 September 2026

> Checklist ini adalah sumber utama untuk **status implementasi aktual**. Master PRD menentukan arah; checklist ini menentukan apa yang sudah selesai, sedang diverifikasi, direncanakan, atau ditunda.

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
| REP-001 | `payment-bot` = canonical Payment Bot aktif | DONE | Local canonical `C:\dev-vir\payment-bot`, HEAD `b2f2fc3` saat normalisasi |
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
| OPS-006 | Restore drill | DONE / MERGED / POSTGRESQL VERIFIED / STABLE ON MAIN | isolated pg_restore drill: source disposable 55447 `viralinmas_ops_backup_test` dan target disposable terpisah 55448 `viralinmas_ops_restore_test`; checksum -> exact identity guard (incl. connected-identity proof, loopback alias normalization, empty target URL refused) -> reset -> pg_restore -> Alembic/row/ORM invariants; failure/success checkpoint persisted dan `restore_tested_at` hanya saat PASS; drill proven 2x; corrupt dump + data-bearing downgrade fail-closed |
| OPS-007 | Queue failure/dead-letter SOP | LOCAL COMPLETE / AUTOMATED TESTED | read-only QueueHealthSummary over telegram_actions/broadcast_jobs/expiry_notifications; ambiguous delivery evidence (delivery_started_at/delivery_checkpoint) excluded from retryable and escalated CRITICAL — never auto retried; fingerprints `queue:<q>:failed`/`:stale`; runbook docs/runbooks/QUEUE_FAILURE_RECOVERY.md |
| OPS-008 | Disk/memory/process monitoring | LOCAL COMPLETE / AUTOMATED TESTED | stdlib-only (shutil.disk_usage + /proc/meminfo/GlobalMemoryStatusEx, no psutil/shell); pid excluded from payloads; thresholds validated 0<warning<critical<=100; alert lifecycle bad->dedupe, healthy->resolve same fingerprint only |
| OPS-009 | TLS/domain expiry monitoring | LOCAL COMPLETE / AUTOMATED TESTED | stdlib ssl probe with verification ENABLED; configured domains only via OPS_TLS_DOMAINS (no arbitrary-host API, SSRF-safe); warning/critical days validated 0<critical<warning; network failure -> unhealthy + deduped alert; automated suite never touches public internet |
| OPS-010 | Release/version monitoring | LOCAL COMPLETE / AUTOMATED TESTED | APP_RELEASE_SHA/VERSION vs APP_RUNNING_*; DB revision dari alembic_version vs head dari migration metadata (no Git executable); healthy/degraded/unhealthy mapping; fingerprint release:web:drift |
| MON-001 | Monitor Bot skeleton | PLANNED | Internal bot |
| MON-002 | `/status` | PLANNED | Read-only |
| MON-003 | `/bots` | PLANNED | Fleet status |
| MON-004 | `/alerts` | PLANNED | Active alerts |
| MON-005 | `/queues` | PLANNED | Queue health |
| MON-006 | `/backups` | PLANNED | Backup status |
| MON-007 | `/incidents` | PLANNED | Incident list |
| MON-008 | Critical Telegram notification | PLANNED | Owner/admin |
| MON-009 | Alert acknowledgement | PLANNED | Audited |
| MON-010 | Remote destructive controls | DEFERRED | Tidak ada di V1 |

---

# F. Website Publik / Storefront

| ID | Item | Status | Catatan |
|---|---|---|---|
| PUB-001 | Public information architecture | PLANNED | `/`, products, pricing, demo |
| PUB-002 | Brand/home page | PLANNED | SaaS style |
| PUB-003 | Product catalog | PLANNED | Data-driven |
| PUB-004 | Payment Bot product page | PLANNED | Flagship |
| PUB-005 | Plan/capability comparison | BLOCKED | Final plan/capability decision |
| PUB-006 | Rental offer presentation | PLANNED | Offer, bukan plan |
| PUB-007 | Source purchase presentation | PLANNED | Offer, bukan plan |
| PUB-008 | Demo mode | PLANNED | Dummy/sandbox only |
| PUB-009 | Public docs | PLANNED | Public |
| PUB-010 | FAQ | PLANNED | Public |
| PUB-011 | Privacy/terms/legal | PLANNED | Sebelum public commerce |
| PUB-012 | Responsive/mobile QA | PLANNED | Public pages |

---

# G. Commerce & Portal Customer

| ID | Item | Status | Catatan |
|---|---|---|---|
| COM-001 | Customer domain terpisah | PLANNED | Bukan Payment Bot VIP user domain |
| COM-002 | Product | PLANNED | Definisi produk |
| COM-003 | ProductPlan | PLANNED | Capability-based |
| COM-004 | Capability | PLANNED | Stable feature ID |
| COM-005 | ProductOffer | PLANNED | RENTAL / SOURCE_PURCHASE |
| COM-006 | Order/OrderItem | PLANNED | Commerce order |
| COM-007 | Payment abstraction | PLANNED | Provider-neutral |
| COM-008 | Payment gateway adapter | BLOCKED | Provider belum dipilih |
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
| RENT-001 | BotDefinition / release model | PLANNED | Runtime metadata |
| RENT-002 | BotInstance | PLANNED | Customer/internal runtime |
| RENT-003 | Version/release tracking | PLANNED | Upgrade safety |
| RENT-004 | Isolated instance provisioning | PLANNED | Preferred V1 |
| RENT-005 | Secure bot-token intake | PLANNED | Tidak plaintext setelah save |
| RENT-006 | Customer-safe configuration UI | PLANNED | Capability-driven |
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
- [ ] Payment gateway/provider.
- [ ] Refund/cancellation policy.
- [ ] Bot token onboarding UX.
- [ ] Model isolation rental setelah prototype pertama.
- [ ] Final legal/privacy/terms.
- [ ] Audit source Media Bot.
- [ ] PRD Menfess detail.

---

# M. Tugas Saat Ini

**Batch aktif:** PHASE 2C — OPERATIONAL MONITORING — LOCAL COMPLETE / MERGE PENDING.
**Terakhir diselesaikan:** `Phase 2B backup/restore stable main` (**DONE / MERGED / STABLE ON MAIN**: `b6498f3` + `00d1afd`, migration `b7c4d1e9f2a3`, 78+53 targeted PASS, 3 real PG PASS, full backend 1058 PASS) — detail lihat CHANGELOG.
**Sedang dikerjakan:** `Phase 2C operational monitoring` (**LOCAL COMPLETE / AUTOMATED TESTED / MERGE PENDING**):
OPS-007..010 implemented (queue health summary read-only + dead-letter classification, stdlib resource monitoring,
TLS expiry checker with configured-domains-only contract, release drift detection) + 4 read-only APIs
(`/operations/queues|system|tls|release`) + one-shot collector `scripts/run_operations_checks.py` (+dry-run)
+ runbooks QUEUE_FAILURE_RECOVERY & OPERATIONS_MONITORING; monitoring tests 46 PASS (40 service + 6 API);
combined targeted 162 PASS (ops+backup+monitoring); collector smoke on real PG 55446 PASS (queues healthy,
release db_revision == head `b7c4d1e9f2a3`); full backend 1104 PASS / 15 gated skips / 0 failed;
no new migration (reuses Phase 2A schema); production untouched; no Telegram live; no deployment.

Status aktual:

- B09B Broadcast Audience Parity **DONE / MERGED** (`5f26bac`);
- B09C Broadcast Delivery Parity **DONE / VERIFIED**: HTML-safe splitting, fail-closed
  validation, oversized media button fix; 42 focused + 102 subset + 804 full
  backend PASS (9 skipped); FE tsc/lint/build PASS; Sol targeted final
  re-review PASS;
- B09D Broadcast Lifecycle / Ops: **DONE / MERGED / STABEL DI MAIN**;
  implementation `c7c2d32` — feat(broadcast): harden lifecycle operations;
  stable main checkpoint `58a1717` (fast-forward, push `origin/main` VERIFIED);
  code audit PASS dan senior final review PASS; safe cancel lifecycle / row
  locking; 35 targeted + 180 broadcast regression PASS (8 skipped), serta 2
  real PostgreSQL lifecycle tests PASS (25 deselected, exit code 0); Telegram
  live / production / deployment BELUM;
- B10 Payment User Control Center: **DONE / MERGED / STABEL DI MAIN**;
  implementation `51532c6` — frontend consolidation only; package-name mapping,
  entitlement empty state, Telegram Action/Audit preview count indicators,
  user-scoped navigation via `?user_id=` query params; OWNER/ADMIN behavior
  preserved; backend/API/DB/migrations untouched; TypeScript/lint/build/final
  review PASS; production / deployment BELUM;
- B11 Payment regression + Telegram E2E: **DONE / MERGED / E2E-STAGING VERIFIED / STABLE ON MAIN**;
  implementation/tests `9ef15be`, staging hardening `94709e9`, stable main checkpoint `1b20b60`
  (fast-forward merged to main); retry/idempotency real PG verified (43 PG PASS); staging execution
  pack (62 PASS, staging subset 181 PASS, full backend 970 PASS / 10 foreign skips); local staging
  rehearsal on dedicated PG `viralinmas_b11_staging` preflight PASS; controlled staging reject PASS
  (dedicated staging bot & recipient, `Processed: 1`, Telegram recipient received, transaction
  rejected, action completed); exactly-once audit proof (`reject.finalize` audit count = 1);
  entitlement zero (count = 0); verifier PASS, rerun safe; production untouched/not deployed;
- B12 PostgreSQL rehearsal/shared roundtrip: **DONE / MERGED / PRODUCTION-SNAPSHOT REHEARSAL VERIFIED / STABLE ON MAIN**
  (commits `265a051`, `fbd52ee`, stable main checkpoint `e4fd44b`); automated synthetic roundtrip PASS;
  rehearsal production snapshot aktual 2026-09-14 (`VIRALINMAS-DOMAINESIA-BACKUP-2026-09-14.tar.gz`,
  SHA256 verified) restored ke disposable local PostgreSQL (`viralinmas_b12_test`), upgrade Alembic
  dari `44e43b77a691` ke head `a1b2c3d4e5f6` sukses, alembic check clean, core table counts preserved,
  invariants/constraints dan Web ORM read smoke PASS; production tidak disentuh / tidak dideploy;
- B13 Payment Owner Operations Completion: **DONE / MERGED / STABLE ON MAIN**
  (implementation `87391da`, stable main checkpoint `ea16461`, fast-forward merged
  to main, `origin/main` push VERIFIED); frontend only, menutup major frontend gaps
  untuk B05 (Manual Sale/Claim), B06 (Support Actions), dan B07 (Rejoin/restore);
  senior review PASS; micro-hardening PASS (stable request_id, literal APPROVE
  confirmation); 100 backend regression PASS (9 skipped); frontend lint/build/type
  validation PASS; production out of scope;
- B03/B03F DONE untuk scope non-production dengan controlled Telegram staging
  happy-path E2E PASS;
- production verification tetap BELUM, production deployment tetap BELUM, dan
  universal exactly-once tidak diklaim;
- B04 Promo Management **LOCAL COMPLETE**; production tetap NOT VERIFIED /
  NOT DEPLOYED;
- B05 Manual Sale / Manual Claim **LOCAL COMPLETE / WEB OWNER PARITY VERIFIED**
  (backend + frontend verified lokal; production belum diverifikasi);
- B06 Support Actions **LOCAL COMPLETE / WEB OWNER PARITY VERIFIED**
  (backend + frontend verified lokal; Telegram live / production belum diverifikasi);
- B07 Rejoin / Restore **LOCAL COMPLETE / WEB OWNER PARITY VERIFIED**
  (backend + frontend verified lokal; production belum diverifikasi);
- WEB MILESTONE CLOSEOUT: **PLANNED**;
- Next development focus: **WEB MILESTONE CLOSEOUT / NEXT PLATFORM PHASE** (fase Payment
  owner-control-plane beserta operational gates B11 dan B12 telah selesai dan stabil di main;
  production verification dan deployment tetap checkpoint terpisah dan tidak diklaim).

**Fresh-PC local setup: LOCAL PASS**, dikonfirmasi owner 2026-09-11:

- PostgreSQL lokal berjalan dan `viralinmas_dev` tersedia;
- Alembic upgrade head dan seed DEV owner berhasil;
- backend/frontend dapat dijalankan dan DEV login berhasil;
- repository lokal dapat diakses.

Panduan owner:

- `docs/tools-owner/START_HERE.md`;
- `docs/tools-owner/AI_OPERATING_RULES.md`;
- `docs/tools-owner/DAILY_WORKFLOW.md`.

GPT Chat menjadi Technical Lead/Reviewer; GPT Work dapat dipakai sebagai Local
Executor jika tersedia. Commit/push tetap berada pada checkpoint owner melalui
VS Code/Git lokal.

Final [audit B03F](../audits/BATCH_03F_TELEGRAM_STAGING_READINESS_AUDIT.md)
mencatat staging happy-path E2E PASS. Production verification tetap **BELUM**.

**Next checkpoint:** Web milestone closeout / next platform phase. Production verification
dan deployment tetap checkpoint terpisah dan tidak diklaim.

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
