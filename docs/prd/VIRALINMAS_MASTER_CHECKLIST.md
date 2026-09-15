# VIRALINMAS MASTER CHECKLIST

**Versi acuan PRD:** 3.0
**Status:** AKTIF — LIVING CHECKLIST
**Terakhir diperbarui:** 15 September 2026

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
| B05 | Manual Sale / Manual Claim | BACKEND LOCAL COMPLETE | OWNER-only Manual Sale + Manual Claim create/redeem, deterministic replay, canonical transaction/outbox/finalizer, audit, promo-safe, 12 targeted + 248 payment regression + 2 real PostgreSQL concurrency tests PASS; frontend/browser/production terpisah |
| B06 | Support actions | BACKEND LOCAL COMPLETE | OWNER-only reply/close/reopen, audited Telegram outbox/worker, deterministic replay, stale/ambiguous delivery safety, 32 targeted + 269 payment regression + 3 real PostgreSQL concurrency/claim tests PASS; frontend/Telegram live/production terpisah |
| B07 | Rejoin/restore management | PLANNED | owner workflow |
| B08 | Package/channel lifecycle policy | PLANNED | retire/delete guard |
| B09 | Broadcast remaining parity | DONE | B09B DONE / MERGED (`5f26bac`); B09C DONE / MERGED; B09D DONE / MERGED / stable on main (implementation `c7c2d32`, main checkpoint `58a1717`) |
| B09B | Broadcast Audience Parity | DONE | Merged to main (`5f26bac`): pending audience, package audience, package/package_id invariant, idempotency hardening, PostgreSQL race handling, blocklist retry safety, isolated PostgreSQL migration rehearsal, Alembic exact supplied-connection proof, final Sol + Astra gates PASS |
| B09C | Broadcast Delivery Parity | DONE | VERIFIED: HTML-safe deterministic splitting (entity/tag atomic, attributed tags preserved, nested order correct), fail-closed pre-send validation (unsupported tags/entities/malformed ditolak sebelum Telegram call), oversized photo/video → media tanpa caption dengan `reply_markup=None`, lalu teks lengkap dengan `reply_markup` hanya pada bagian teks terakhir; short-caption media tetap mendukung `reply_markup`; 42 focused + 102 regression subset + 804 full backend (9 skipped) PASS; FE tsc/lint/build PASS; Sol targeted final re-review PASS; Telegram live/production BELUM |
| B09D | Broadcast Lifecycle / Ops | DONE / MERGED | Implementation `c7c2d32` — feat(broadcast): harden lifecycle operations; stable main checkpoint `58a1717` (fast-forward, no merge commit); `origin/main` push VERIFIED; code audit PASS, no fixes; senior final review PASS; safe cancel lifecycle / row locking; 35 targeted + 180 broadcast regression PASS (8 skipped); 2 real PostgreSQL lifecycle tests PASS (25 deselected, exit 0) against dedicated local test DB; Telegram live/production BELUM |
| B10 | Payment User Control Center consolidation | DONE | Implementation `51532c6` — frontend consolidation only; package-name mapping, entitlement empty state, Telegram Action/Audit preview with truthful count indicators, user-scoped navigation via `?user_id=` query params, Telegram Actions and Audit Logs pages accept valid user_id filtering; OWNER/ADMIN role behavior preserved; backend/API/DB/migrations untouched; TypeScript/lint/build/final review PASS; production belum diklaim |
| B11 | Payment regression + Telegram E2E | IN PROGRESS / BLOCKED ON ENVIRONMENT | Checkpointed on separate branch `feat/b11-payment-regression-e2e` at `06e5270`, NOT merged to main. B11B+C DONE / VERIFIED (commit `9658a0e`, PostgreSQL 16 10 passed, non-PG 560 passed / 4 skipped, senior review PASS, production source unchanged); B11D readiness DONE (29 staging harness + 93 targeted transaction regression PASS, no code change); B11D live controlled reject E2E BLOCKED — staging PostgreSQL, staging bot/token + expected bot ID, staging allowlists missing; NOT a source defect; overall NOT DONE |
| B12 | PostgreSQL rehearsal/shared roundtrip | IN PROGRESS | automated/local DONE / VERIFIED (synthetic); OWNER production-snapshot gate REMAINS |

## Functional parity

| ID | Domain | Status | Catatan |
|---|---|---|---|
| PAY-001 | Payment users/read management | DONE | Existing baseline |
| PAY-002 | Transaction list/detail | DONE | Existing baseline |
| PAY-003 | Transaction approve/reject queue | DONE | B01 |
| PAY-004 | Transaction approve/reject worker | DONE | B02 LOCAL PASS; automated tests + local safety smoke lulus; staging/production pending |
| PAY-005 | Transaction recovery/manual resolution | VERIFY | B03C+D pushed; B03E real PostgreSQL recovery safety/liveness LOCAL PASS; Telegram E2E/staging/production belum |
| PAY-006 | Package create/edit/visibility | DONE | Existing baseline |
| PAY-007 | Package safe retire/delete policy | PLANNED | Stable-ID guard |
| PAY-008 | Payment settings termasuk `main_caption` | DONE | Prior batch |
| PAY-009 | Membership revoke/restore | DONE | Existing baseline |
| PAY-010 | Blocklist | DONE | Existing baseline |
| PAY-011 | Talent management | DONE | Prior batch |
| PAY-012 | Promo management | LOCAL COMPLETE | Backend dan frontend sudah AUTOMATED TESTED / LOCAL BUILD PASS / LOCAL BROWSER SMOKE PASS; `is_active`, OWNER CRUD/lifecycle, audit, quota/reservation integrity, promo code validation, request-state overlap hardening, dan promo unlimited telah tercakup; production belum diverifikasi, belum dideploy, dan out of scope untuk checkpoint ini |
| PAY-013 | Manual sales/claims | BACKEND LOCAL COMPLETE | B05 backend automated + disposable PostgreSQL PASS; frontend/browser/production belum diklaim |
| PAY-014 | Support read | DONE | Existing baseline |
| PAY-015 | Support reply/close/reopen | BACKEND LOCAL COMPLETE | B06 API/domain/worker automated + disposable PostgreSQL PASS; frontend/Telegram live/production belum diklaim |
| PAY-016 | Rejoin management | PLANNED | B07 |
| PAY-017 | Channel management | IN PROGRESS | create/update ada; lifecycle pending |
| PAY-018 | Broadcast | DONE | B09B/B09C/B09D parity complete and merged to main (`5f26bac`/`76905ec`/`58a1717`); audit gates PASS; Telegram live/production belum diklaim |
| PAY-019 | Telegram action monitoring | DONE | Existing baseline |
| PAY-020 | Audit trail | DONE | Existing baseline |
| PAY-021 | Dangerous recovery tetap guarded | VERIFY | OWNER-only + RECOVER + validated identity + atomic audit; real PostgreSQL retry-cap/crash recovery PASS; B03F-1 offline foundation LOCAL PASS; recovery-after-flags-disabled policy masih open |

### Exit criteria Payment phase

- [ ] Operasi owner penting tidak lagi membutuhkan panel Telegram lama.
- [ ] Approve/reject transaction aman dan E2E-tested.
- [ ] Tidak ada fuzzy package matching dalam financial/access finalization.
- [ ] Retry/idempotency diuji.
- [ ] Promo/manual/support/rejoin memiliki Web parity.
- [ ] Failure recovery terdokumentasi.
- [ ] Local/staging regression lulus.
- [ ] README dan checklist sesuai implementasi.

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
| OPS-001 | Unified health/heartbeat model | PLANNED | API + bot runtime + worker |
| OPS-002 | Alert severity model | PLANNED | INFO/WARNING/CRITICAL |
| OPS-003 | Incident model | PLANNED | ack/resolution/history |
| OPS-004 | Automated PostgreSQL backup | PLANNED | retention |
| OPS-005 | Off-server backup | PLANNED | encrypted/Drive policy |
| OPS-006 | Restore drill | PLANNED | isolated DB |
| OPS-007 | Queue failure/dead-letter SOP | PLANNED | retry/manual resolution |
| OPS-008 | Disk/memory/process monitoring | PLANNED | threshold |
| OPS-009 | TLS/domain expiry monitoring | PLANNED | alert |
| OPS-010 | Release/version monitoring | PLANNED | detect drift |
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

**Batch aktif:** `B12 — PostgreSQL rehearsal/shared roundtrip` (current branch
`feat/b12-postgres-roundtrip`): automated/local proof **DONE / VERIFIED**
(synthetic); overall **IN PROGRESS / OWNER OPERATIONAL GATE REMAINS**.
B11 is separate branch `feat/b11-payment-regression-e2e` at `06e5270`,
**IN PROGRESS / BLOCKED ON ENVIRONMENT**, not merged to main.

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
- B11 regression + Telegram E2E: **IN PROGRESS / BLOCKED ON ENVIRONMENT**
  (checkpointed on separate branch `feat/b11-payment-regression-e2e` at
  `06e5270`, not merged to main; B11 code not in this branch/main);
  B11B+C DONE / VERIFIED, B11D readiness DONE, B11D live E2E BLOCKED on
  staging resources (staging PostgreSQL, staging bot/token + expected bot ID,
  staging allowlists missing); overall NOT DONE;
- B12 PostgreSQL rehearsal/shared roundtrip: **automated/local DONE /
  VERIFIED** — real PostgreSQL 16.15 disposable, fresh Alembic head
  `a1b2c3d4e5f6` + second upgrade safe, synthetic legacy import,
  normalization, rollback, import safety, sequence reset, schema contract,
  external → Web, Web → external, isolation; **10 B12 PG PASS**, **14 import
  regression PASS**, **816 full backend PASS / 10 skipped**; production
  untouched/snapshot NOT READ; overall **IN PROGRESS / OWNER OPERATIONAL GATE
  REMAINS** (latest production snapshot rehearsal, hanya setelah explicit
  OWNER authorization; production NOT verified);
- WEB MILESTONE CLOSEOUT: **PLANNED**;
- B03/B03F DONE untuk scope non-production dengan controlled Telegram staging
  happy-path E2E PASS;
- production verification tetap BELUM, production deployment tetap BELUM, dan
  universal exactly-once tidak diklaim;
- optional no-resend rerun dijadwalkan pada B11;
- B04 Promo Management **LOCAL COMPLETE**; production tetap NOT VERIFIED /
  NOT DEPLOYED;
- B05 Manual Sale / Manual Claim backend **BACKEND LOCAL COMPLETE**; frontend,
  browser smoke, dan production tetap terpisah;
- B06 Support Actions backend **BACKEND LOCAL COMPLETE / AUTOMATED TESTED /
  DISPOSABLE POSTGRESQL VERIFIED**: OWNER-only reply/close/reopen, audited
  outbox/worker, replay safety, row locking, serta ambiguous no-resend guard;
- evidence B06: **32 targeted passed**, **269 payment regression passed**, dan
  **3 disposable PostgreSQL concurrency/claim tests passed**;
- frontend B06, Telegram live, production verification, dan deployment belum
  dilakukan atau diklaim.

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

**Next checkpoint:** B11D controlled Telegram reject staging E2E after staging
resources restored (separate branch `feat/b11-payment-regression-e2e`), and
B12 production-snapshot rehearsal after explicit OWNER authorization (current
branch `feat/b12-postgres-roundtrip`). Production verification and deployment
tetap checkpoint terpisah dan tidak diklaim.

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
