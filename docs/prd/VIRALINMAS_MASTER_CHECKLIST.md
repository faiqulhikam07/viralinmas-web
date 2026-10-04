# VIRALINMAS MASTER CHECKLIST

**Versi acuan PRD:** 3.0
**Status:** AKTIF — LIVING CHECKLIST
**Terakhir diperbarui:** 2 Oktober 2026

> Checklist ini adalah sumber utama untuk **status implementasi aktual**. Master PRD menentukan arah; checklist ini menentukan apa yang sudah selesai, sedang diverifikasi, direncanakan, atau ditunda.

## OWNER PORTFOLIO OVERVIEW

| AREA | STATUS | RINGKASAN | NEXT |
|---|---|---|---|
| **1. WEB / PLATFORM CORE** | DONE | Core architecture, security, auth baseline, ops, DB migration | Maintain deployment contracts |
| **2. PAYMENT BOT** | PROSES | Core/business logic mature; owner sedang re-audit UX/UI owner + user di luar repo Web; jangan anggap UX final | UX/UI re-audit oleh owner |
| **3. PAYMENT WEB CONTROL** | DONE LOCAL | Web control plane untuk Payment Bot selesai lokal (PAY-023/P14); READY FOR PRE-DEPLOY GATE, bukan production verified | Pre-deploy gate |
| **4. PAYMENT WEB UX** | DONE LOCAL | Payment Web UX UI01–UI05 selesai lokal; final browser QA PASS (90/90 fresh-load, 84 navigations, 1440/1024/390, dark+light, no overflow/JS errors/hydration errors); coverage limitation: detail routes without DEV records not runtime-tested | HOLD — awaiting owner next domain |
| **5. MEDIA BOT** | PROSES | Bot belum siap; PRD/migration readiness belum final | Audit & finalisasi PRD |
| **6. MEDIA → WEB INTEGRATION** | PARKED | Integrasi Web ditunda hingga bot mature | Menunggu bot ready |
| **7. MENFESS BOT** | PROSES | Bot belum siap; PRD/migration readiness belum final | Finalisasi konsep & PRD |
| **8. MENFESS → WEB INTEGRATION** | PARKED | Integrasi Web ditunda hingga bot mature | Menunggu bot ready |
| **9. MONITORING / BOT FLEET** | DONE LOCAL | Monitor Bot v1 local; backup read local | Notifikasi cloud/off-server |
| **10. PUBLIC WEBSITE / STORE** | DONE | Storefront DONE (katalog, pricing, legal, checkout staging); real DOKU SUCCESS → PAID closure PROSES | Close real payment proof |
| **11. CUSTOMER PORTAL** | PROSES | Shell + read APIs + Telegram login ada; belum DONE | Sisa commerce/customer + hardening |
| **12. RENTAL BOT** | PARKED | COM-012 commercial entitlement DONE LOCAL; RENT-002A (R02) identity-link DONE LOCAL incl. real PostgreSQL gate; provisioning/continuation PARKED | Menunggu instruksi owner untuk R03/RENT-004 |
| **13. SOURCE CODE SALES** | PARKED | COM-011 purchase/delivery entitlement DONE LOCAL; storage/final continuation PARKED | Menunggu instruksi owner |

**Status dipakai:** `DONE` = selesai; `DONE LOCAL` = selesai lokal, belum production verified; `PROSES` = sedang berjalan/belum penuh; `PLANNING` = belum mulai; `PARKED` = ditunda eksplisit owner.

**Portfolio execution state:** Payment Web UX UI01–UI05 DONE LOCAL. Auth/Security non-payment selesai: WEB-AUTH-01 s.d. 10 sudah merged ke `main` dan Final Auth checkpoint sudah menutup `AUTH-003` s.d. `AUTH-011` pada level code + automated verification, termasuk drift Alembic `admin_auth_tokens`. Temporary `docs/TASK.md` sudah dihapus. Tidak ada active task Web Auth; status `PLANNING` lain di tabel bukan active task.

## Legenda Status

| Status | Arti |
|---|---|---|
| `DONE` | Implementasi selesai dan sudah diterima sebagai bagian repo/project |
| `DONE LOCAL` | Selesai dan terverifikasi lokal; belum production verified |
| `PROSES` | Sedang coding, testing, review, integrasi, atau belum selesai penuh |
| `PLANNING` | Belum mulai, menunggu PRD/konsep, atau future scope |
| `PARKED` | Ditunda eksplisit oleh owner; jangan dikerjakan sampai ada instruksi |

*(Catatan teknis verifikasi seperti LOCAL, STABLE ON MAIN, MERGED tetap dipertahankan dalam narasi bila relevan sebagai bukti, tetapi tidak sebagai status utama Owner).*

---

# A. Tata Kelola & Dokumentasi

| ID | Item | Status | Catatan |
|---|---|---|---|
| GOV-001 | Master PRD v3.0 menjadi arah utama project | DONE | Disusun ulang dalam Bahasa Indonesia |
| GOV-002 | Living Master Checklist dibuat | DONE | File ini |
| GOV-003 | Workflow branch task + test/CI + owner merge ditetapkan | DONE | Branch non-main boleh dikerjakan agent yang sudah diberi izin GitHub; PR tidak wajib; merge main/production tetap butuh approval owner |
| GOV-004 | README project wajib diupdate per batch terkait | DONE | Aturan proses |
| GOV-005 | Struktur docs dirapikan menjadi `prd/`, `architecture/`, `project/`, `audits/`, `archive/` | DONE | Batch docs cleanup lokal |
| GOV-006 | Dokumen lama ditandai historical/superseded | DONE | Di `docs/archive/` |
| GOV-007 | DOCX versi PRD disimpan ke Drive | PLANNING | Owner menyimpan artifact |
| GOV-008 | Fresh-PC bootstrap + Chat/Work prompt owner | DONE | LOCAL PASS, konfirmasi owner 2026-09-11: PostgreSQL lokal, `viralinmas_dev`, Alembic head, seed DEV owner, backend/frontend, dan DEV login berhasil |
| DEPLOY-001 | Environment contract finalization | DONE | Repo contract reconciled to owner-provided production: Netlify storefront external to VPS deploy, VPS Nginx→FastAPI, dedicated `viralinmas-login-bot`, split-only deploy script excludes Payment Bot/9Router/legacy frontend, Nginx 1.24 HTTP/2 syntax, environment names documented without secret values; focused validation PASS; no deploy/restart/migration performed by this task |

---

# B. Peran Repository

| ID | Item | Status | Catatan |
|---|---|---|---|
| REP-001 | `payment-bot` = canonical Payment Bot aktif | DONE | Local canonical `C:\dev-vir\payment-bot`; verified local HEAD `27fde24` pada 2026-09-20 |
| REP-002 | Repository Payment legacy diarsipkan lokal | DONE | History Git dan perubahan owner dipertahankan di `_archive/2026-09-11-normalization/` |
| REP-003 | `viralinmas-web` = project platform/control-plane aktif | DONE | Main development |
| REP-004 | Setiap repo memiliki Git history lokal | DONE | Mode development sekarang |
| REP-005 | GitHub remote | PROSES | Remote saat ini tetap digunakan; rename/ownership normalization menunggu owner dan tidak dilakukan pada batch lokal |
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
| B04 | Promo management | DONE | Backend lifecycle/reservation, frontend list/create/edit/lifecycle, promo code validation, request-state overlap hardening, dan final local browser smoke sudah PASS pada level lokal/non-production; automated promo tests PASS; TypeScript, ESLint, dan Next.js build PASS; production belum diverifikasi, belum dideploy, dan out of scope untuk checkpoint ini |
| B05 | Manual Sale / Manual Claim | DONE | OWNER-only Manual Sale (`/payment/manual-sales`) + Manual Claim create/redeem (`/payment/manual-claims`, `/[claim_code]`), deterministic replay, canonical transaction/outbox/finalizer, audit, promo-safe, stable request_id, 12 targeted + 248 payment regression + 2 real PostgreSQL concurrency tests PASS; frontend B13 implemented and validated (lint/build PASS); production belum diverifikasi / out of scope |
| B06 | Support actions | DONE | OWNER-only reply/close/reopen (`/payment/support`), audited Telegram outbox/worker, deterministic replay, stale/ambiguous delivery safety, explicit confirmations, reopen local/no-outbox, 32 targeted + 269 payment regression + 3 real PostgreSQL concurrency/claim tests PASS; frontend B13 complete and validated (lint/build PASS); Telegram live / production tetap belum diverifikasi |
| B07 | Rejoin/restore management | DONE | Rejoin / restore owner operations: backend service/API/real PostgreSQL harness sudah complete; frontend B13 (`/payment/rejoin`) pending/all requests, detail/readiness, blocker inspection, approve/reject, literal APPROVE confirmation, backend can_approve/blockers authoritative, double-submit guard; lint/build PASS; production out of scope |
| B08 | Package/channel lifecycle policy | DONE | Package/channel retire-reactivate V1; hard delete disabled (409); visible package usable-access guard; bound/inactive channel guards; shared PaymentChannel row locking; real PostgreSQL validation PASS. |
| B09 | Broadcast remaining parity | DONE | B09B DONE / MERGED (`5f26bac`); B09C DONE / MERGED; B09D DONE / MERGED / stable on main (implementation `c7c2d32`, main checkpoint `58a1717`) |
| B09B | Broadcast Audience Parity | DONE | Merged to main (`5f26bac`): pending audience, package audience, package/package_id invariant, idempotency hardening, PostgreSQL race handling, blocklist retry safety, isolated PostgreSQL migration rehearsal, Alembic exact supplied-connection proof, final Sol + Astra gates PASS |
| B09C | Broadcast Delivery Parity | DONE | VERIFIED: HTML-safe deterministic splitting (entity/tag atomic, attributed tags preserved, nested order correct), fail-closed pre-send validation (unsupported tags/entities/malformed ditolak sebelum Telegram call), oversized photo/video → media tanpa caption dengan `reply_markup=None`, lalu teks lengkap dengan `reply_markup` hanya pada bagian teks terakhir; short-caption media tetap mendukung `reply_markup`; 42 focused + 102 regression subset + 804 full backend (9 skipped) PASS; FE tsc/lint/build PASS; Sol targeted final re-review PASS; Telegram live/production BELUM |
| B09D | Broadcast Lifecycle / Ops | DONE / MERGED | Implementation `c7c2d32` — feat(broadcast): harden lifecycle operations; stable main checkpoint `58a1717` (fast-forward, no merge commit); `origin/main` push VERIFIED; code audit PASS, no fixes; senior final review PASS; safe cancel lifecycle / row locking; 35 targeted + 180 broadcast regression PASS (8 skipped); 2 real PostgreSQL lifecycle tests PASS (25 deselected, exit 0) against dedicated local test DB; Telegram live/production BELUM |
| B10 | Payment User Control Center consolidation | DONE | Implementation `51532c6` — frontend consolidation only; package-name mapping, entitlement empty state, Telegram Action/Audit preview with truthful count indicators, user-scoped navigation via `?user_id=` query params, Telegram Actions and Audit Logs pages accept valid user_id filtering; OWNER/ADMIN role behavior preserved; backend/API/DB/migrations untouched; TypeScript/lint/build/final review PASS; production belum diklaim |
| B11 | Payment regression + Telegram E2E | DONE | Commits: implementation/tests `9ef15be` + staging hardening `94709e9` + stable main checkpoint `1b20b60` (fast-forward merged to main); retry/idempotency real PG verified (43 PG PASS); staging execution pack (62 PASS, staging subset 181 PASS, full backend 970 PASS / 10 foreign skips); local staging rehearsal on dedicated PG `viralinmas_b11_staging` preflight PASS; controlled staging reject PASS: dedicated staging bot & recipient, `Processed: 1`, Telegram recipient received, transaction rejected, action completed (`attempt_count = 1`, `completed_at` present, `last_error` absent), exactly-once audit proof (`reject.finalize` audit count = 1), entitlement zero (count = 0), verifier PASS, rerun/second verification owner-confirmed safe; production untouched/not deployed |
| B12 | PostgreSQL rehearsal/shared roundtrip | DONE | Commits `265a051` + `fbd52ee` + stable main checkpoint `e4fd44b`; synthetic PG rehearsal + import + roundtrip PASS; latest available canonical production backup 2026-09-14 (`VIRALINMAS-DOMAINESIA-BACKUP-2026-09-14.tar.gz`, SHA256 verified) restored into disposable local PostgreSQL (`viralinmas_b12_test`, port 55442), source revision `44e43b77a691` upgraded to head `a1b2c3d4e5f6`, alembic check clean, core row counts preserved (users: 668, vip_packages: 5, transactions: 161, transaction_items: 19, member_links: 379, manual_claims: 0, vip_entitlements: 344, broadcast_jobs: 0, promos: 2), schema/constraint/ORM read smoke PASS; live production untouched, deployment NOT performed |
| B13 | Payment Owner Operations Completion | DONE | Frontend only: Manual Sale (`/payment/manual-sales`), Manual Claim (`/payment/manual-claims`, `/[claim_code]`), Support Actions (`/payment/support reply/close/reopen`), Rejoin (`/payment/rejoin approval/rejection`); owner navigation updated; implementation `87391da`, stable main checkpoint `ea16461` (fast-forward merged to main); senior review PASS, micro-hardening PASS; 100 backend regression PASS (9 skipped), lint/build PASS; production out of scope |

| B14 | Payment Closeout Lifecycle | DONE | evidence: implementation bdb0519; stable main 6475e69; package/channel lifecycle V1; recovery Web parity; PostgreSQL locking validation; full backend 864 PASS / 10 skipped; B14 PG 13 PASS; frontend type/lint/build PASS; Sol + Astra PASS; no migration; production not verified |

## Functional parity

| ID | Domain | Status | Catatan |
|---|---|---|---|
| PAY-001 | Payment users/read management | DONE | Existing baseline |
| PAY-002 | Transaction list/detail | DONE | Existing baseline |
| PAY-003 | Transaction approve/reject queue | DONE | B01 |
| PAY-004 | Transaction approve/reject worker | DONE | B02 LOCAL PASS; automated tests + local safety smoke lulus; staging/production pending |
| PAY-005 | Transaction recovery/manual resolution | DONE | B03C+D pushed; B03E real PostgreSQL recovery safety/liveness LOCAL PASS; Telegram E2E/staging/production belum |
| PAY-006 | Package create/edit/visibility | DONE | Existing baseline |
| PAY-007 | Package safe retire/delete policy | DONE | retire/reactivate V1 only; hard delete disabled; PATCH is_visible blocked; reactivate validates usable access; LOCAL COMPLETE / VERIFIED |
| PAY-008 | Payment settings termasuk `main_caption` | DONE | Prior batch |
| PAY-009 | Membership revoke/restore | DONE | Existing baseline |
| PAY-010 | Blocklist | DONE | Existing baseline |
| PAY-011 | Talent management | DONE | Prior batch |
| PAY-012 | Promo management | DONE | Backend dan frontend sudah AUTOMATED TESTED / LOCAL BUILD PASS / LOCAL BROWSER SMOKE PASS; `is_active`, OWNER CRUD/lifecycle, audit, quota/reservation integrity, promo code validation, request-state overlap hardening, dan promo unlimited telah tercakup; production belum diverifikasi, belum dideploy, dan out of scope untuk checkpoint ini |
| PAY-013 | Manual sales/claims | DONE | B05 backend automated + disposable PostgreSQL PASS; B13 frontend Manual Sale & Claim implemented, OWNER-only, stable request_id, validation PASS; production belum diverifikasi |
| PAY-014 | Support read | DONE | Existing baseline |
| PAY-015 | Support reply/close/reopen | DONE | B06 API/domain/worker automated + disposable PostgreSQL PASS; B13 frontend reply/close/reopen complete with explicit confirmations; Telegram live/production belum diverifikasi |
| PAY-016 | Rejoin management | DONE | Backend service/API PASS; B13 frontend `/payment/rejoin` approve/reject, literal APPROVE confirmation, blocker inspection complete; production belum diverifikasi |
| PAY-017 | Channel management | DONE | retire/reactivate V1 only; hard delete disabled; bound/inactive channels blocked; identity mutation safety with row-level locking; LOCAL COMPLETE / VERIFIED |
| PAY-018 | Broadcast | DONE | B09B/B09C/B09D parity complete and merged to main (`5f26bac`/`76905ec`/`58a1717`); audit gates PASS; Telegram live/production belum diklaim |
| PAY-019 | Telegram action monitoring | DONE | Existing baseline |
| PAY-020 | Audit trail | DONE | Existing baseline |
| PAY-021 | Dangerous recovery tetap guarded | DONE | execution-disabled state does NOT create unsafe fallback; recovery fails closed; exact transaction items/package identity required; no fuzzy matching; retry cap/checkpoint rules enforced |
| PAY-022 | Broadcast Selective Parity Cleanup | DONE | Selective parity: NEW broadcast hanya `all_users`/`active_members` (422 untuk legacy NEW plan); historical `pending`/`package` tetap readable/dispatchable + snapshot usable tanpa rewrite; tanpa migration; production-only gates: production payment-provider/live callback verification (provider canonical belum dibuktikan), deployment, production migration verification |
| PAY-023 | Broadcast Channel/Group Strict-Green Parity | DONE | NEW audience menambah `channel_group`; canonical backend strict-green untuk discovery/planning/every worker attempt; existing registry sources only; user/chat exactly-one recipient + JSONB snapshot + fingerprint; Alembic linear head. Production/deploy/live Telegram belum diverifikasi. |

#### PAY-022 — Broadcast Selective Parity Cleanup (historical baseline)

- **Status:** DONE (P12, stable main `b20f628`). Kontrak write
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

- **Status:** DONE (P14, stable main `0eafcd0`).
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
| AUTH-001 | DEV owner username/password dari environment | DONE | Local development; secret tidak dicommit/ditulis di docs/report |
| AUTH-002 | DEV seed menolak production mode | DONE | Safety baseline |
| AUTH-003 | Production owner login verified email + password | DONE | Login menerima username **dan** verified email. Bila `AUTH_OWNER_EMAIL_LOGIN_ENFORCED=true`, OWNER wajib login memakai email yang sudah terverifikasi; flag default `false` demi rollout aman dan diaktifkan operator saat production siap. Password reset provider-neutral ikut terimplementasi: request non-enumerating, token single-use, penyelesaian mencabut seluruh session aktif admin tersebut. Bukti: `backend/app/services/admin_identity_service.py`, `backend/app/services/auth_service.py::login_admin`, `backend/tests/test_admin_owner_email_auth.py` (5 tests). Tidak ada production action |
| AUTH-004 | Owner email verification | DONE | Token sekali pakai `secrets.token_urlsafe(48)`, hanya SHA-256 hash yang disimpan (`admin_auth_tokens`), TTL 30 menit bounded 5–1440, issuance baru membatalkan token aktif sebelumnya, rollback bila email gagal terkirim, audit `auth.owner_email_verification.request` + `auth.owner_email_verified`. Endpoint `POST /auth/owner-email/request-verification` (OWNER + fresh re-auth) dan `POST /auth/owner-email/verify`. Email provider-neutral via `auth_email_service` (SMTP), fail closed saat belum dikonfigurasi. Bukti: `backend/tests/test_admin_owner_email_auth.py` |
| AUTH-005 | Admin pending/invitation state | DONE | `admin_users.admin_status` = PENDING/INVITED/ACTIVE (migration `6f708192a3b4`). `invite_admin` membuat ADMIN **inactive**, status PENDING, grant permission kosong, jadi belum punya privilege apa pun sebelum aktivasi. Bukti: `backend/app/models/admin_user.py`, `backend/tests/test_admin_invitation_activation.py::test_invited_admin_has_no_privilege_before_activation` |
| AUTH-006 | Penambahan admin memerlukan owner approval | DONE | `invite_admin` OWNER-only + fresh re-auth + audited, dan menghasilkan approval link single-use ke OWNER. `approve_admin_invitation` hanya jalan dari PENDING, memvalidasi purpose token, dan mentransisi PENDING → INVITED sambil menerbitkan invitation token ke email ADMIN. Token approval tidak memberi akses lain. Bukti: `backend/tests/test_admin_invitation_activation.py::test_approval_requires_valid_token_and_is_single_use`, `::test_invite_requires_fresh_owner_password_and_admin_cannot_invite` |
| AUTH-007 | Admin verify email + set password | DONE | `activate_invited_admin` hanya dari INVITED + `is_active is False`, memverifikasi email, mengganti password (min 12 char), memberi baseline grant, lalu mengaktifkan. Token invitation tidak dapat dipakai sebagai token reset password. Bukti: `backend/tests/test_admin_invitation_activation.py::test_full_invitation_activation_happy_path`, `::test_activation_login_session_matches_architecture`, `::test_invitation_token_does_not_grant_password_reset` |
| AUTH-008 | Granular admin permissions | DONE | `admin_permissions` menyimpan grant exact per ADMIN; OWNER bypass tanpa baris grant. Semua route ADMIN-readable legacy dipetakan ke satu permission exact dan fail closed bila belum dipetakan. Effective permission dihitung server dan dikembalikan pada login maupun `GET /auth/me`; pencabutan grant langsung hilang pada fetch berikutnya tanpa sesi baru. `AuthUser` frontend memakai kosakata permission yang sama dan navigasi menyembunyikan link yang tidak diizinkan. Mutasi permission tetap OWNER-only + fresh re-auth sebelum target lookup + audit. Migration `2b3c4d5e6f70`, `3c4d5e6f7081`, `4d5e6f708192`. Bukti: `backend/tests/test_admin_permissions.py`, `test_admin_permission_coverage.py`, `test_auth_identity_permissions.py` |
| AUTH-009 | Login rate limiting | DONE | WEB-AUTH-01 merged: server-authoritative DB-backed `admin_login_attempts` (5 failed/5min per normalized IP+identifier, sliding window, generic invalid-login response, success resets throttle, no credential stored), PostgreSQL advisory-lock concurrency proof; migration `1a2b3c4d5e6f`; no production claim |
| AUTH-010 | Sensitive-action re-auth | DONE | Satu shared guard `require_fresh_owner_password()` menutup **61** high-risk Web control-plane mutation. Proof diverifikasi sebagai statement pertama endpoint, **sebelum** target lookup, sehingga target ada/tidak tidak bocor. Missing proof → `422` yang menyebut `owner_password`; proof salah → `403 "Konfirmasi password OWNER gagal."` yang identik untuk target ada maupun tidak. Throttle `reauth:*` tetap berlaku. Password tidak pernah disimpan, di-log, di-audit, dan tidak pernah sampai ke domain service (`*Request` schema + `service_payload()`). `operations` write API tetap OWNER-only + audited sebagai intentional non-candidate karena service layer yang sama juga dipakai `scripts/run_operations_checks.py` dan Monitor Bot `/ack`; provider webhook, customer portal auth, dan self-service logout/revoke juga intentional non-candidate. **Final Auth slice additionally:** matrix `COVERED_MUTATIONS` diverifikasi otomatis terhadap router sungguhan (`test_covered_matrix_matches_every_guarded_route`), `POST /payment/talents` create ditambahkan ke matrix, dan enam payment admin page yang belum mengirim proof (broadcast templates, channels, package management, promos, talents, VS config) sekarang prompt/clear password OWNER seperti 25 halaman lainnya — sebelumnya form tersebut gagal `422`/`403`. Total covered UI surface: 25 halaman admin |
| AUTH-011 | Customer Telegram passwordless identity | DONE | V1 adapter diaudit: challenge opaque + hashed, TTL bounded, purpose-bound; proof Telegram diverifikasi server-side (HMAC-SHA256 atas message kanonik, constant-time compare, configured `key_id`/`bot_key`, skew window); `telegram_user_id` hanya diterima dari proof terverifikasi; replay `event_id` tersimpan atomik; `PENDING → VERIFIED → CONSUMED` single-use lewat conditional update; binding customer server-authoritative dengan retry `IntegrityError`; session token server-side, HttpOnly `SameSite=Lax` (+`Secure` di production). Gap yang ditutup: empat entry point publik tanpa rate limit → `customer_telegram_rate_limit.py` memakai `admin_login_attempts` + advisory lock pada namespace `ctlg:` (request 10/source + global 600; status 1200/source + 240/challenge; exchange 10/source + 5/challenge; proof 120/source + 600 per `key_id`), identifier di-hash, `429` generik fail closed **sebelum** lookup apa pun. Plus `Cache-Control: no-store` pada response request/proof-error dan parity atribut cookie saat logout. Bukti: `backend/tests/test_customer_telegram_login_security.py` (39 tests) + modul concurrency PostgreSQL opt-in (4 tests) |

**Password/credential policy (owner decision, 2026-10-02):** routine DEV/test credential management harus di-handle agent bila aman — inspect → reuse → provision dedicated DEV/test resource jika perlu; jangan meminta owner berulang kali mengurus password/database/service untuk development rutin. Nilai secret tidak boleh masuk repo/docs/report/chat dan credential production tidak boleh dipakai untuk DEV. Password OWNER untuk fresh re-auth adalah secret terpisah: backend wajib memverifikasi pada aksi sensitif yang sudah dikontrak, session saja tidak menggantikan re-auth, anti-probing melakukan re-auth sebelum target lookup, UI membersihkan field password setelah mutation flow, dan bypass/default/hardcoded password dilarang.

**WEB-AUTH-01 (merged):** reuses `AdminSession` for self-service session controls — `GET /auth/sessions`, `POST /auth/sessions/revoke` (ownership-enforced), `POST /auth/sessions/revoke-all-others` (keeps current session). API exposes safe metadata only (never token/hash); audit via existing `AuditLog` (`auth.session_revoke`, `auth.logout_all_others`) with no password/cookie/token written. Frontend security UI at `/admin/sessions`. No production action.

**WEB-AUTH-02 (merged):** fresh OWNER re-auth untuk selected sensitive ADMIN create/status mutation, anti-target-probing, re-auth throttle, revoke ADMIN sessions saat deactivated, serta konfirmasi password OWNER di UI. Surface high-risk lain kemudian dikonversi eksplisit pada WEB-AUTH-09 dan slice AUTH-010, sampai 61 mutation terlindungi.

**WEB-AUTH-03 (merged, `main @ 644bde0`):** granular permission baseline dengan `audit.read` + `bots.read`, migration `2b3c4d5e6f70`, existing/new ADMIN grant compatibility, owner-only permission mutation dengan fresh re-auth sebelum target lookup, dan UI checkbox permission. Validation sebelum merge: 1704 backend passed / 24 skipped / 0 failed, Alembic head/check PASS, frontend lint/build PASS, deployment validation PASS. `AUTH-008` tetap PARTIAL/PROSES karena coverage baru pilot surfaces.

**WEB-AUTH-09 (merged `main @ 260da7a`):** satu shared guard `require_fresh_owner_password()` menutup 44 high-risk Web control-plane mutation (dari 15). Missing proof menghasilkan `422` yang menyebut `owner_password`; proof salah menghasilkan `403` generik yang identik untuk target ada maupun tidak, karena verifikasi selalu jalan sebelum target lookup. Password tidak pernah disimpan, di-log, di-audit, atau diteruskan ke domain service — HTTP request schema dipisah dari domain payload schema dan `service_payload()` yang meneruskan payload bersih. Pemisahan itu juga menutup kebocoran secret nyata di `update_package`, yang menerapkan `model_dump()` field-per-field dengan `setattr` sehingga password OWNER sebelumnya bisa masuk ke baris ORM dan ke `changed_fields` audit. Frontend: sembilan halaman admin meminta `Password OWNER saat ini`, menonaktifkan aksi saat kosong, dan mengosongkan field setelah percobaan selesai baik sukses maupun gagal. Validation: backend 1828 passed / 25 skipped / 0 failed (urutan tetap dan acak), frontend `tsc`/lint/build PASS, `alembic check` UNVERIFIED karena tidak ada `DATABASE_URL` lokal dan tidak ada model atau revisi Alembic yang berubah pada slice ini. Tiga bug isolasi test yang sudah ada sebelumnya (bukan dari slice ini) ikut diperbaiki: `tests/test_backup_service.py`, `tests/test_operations_service.py`, dan `tests/test_operational_monitoring_service.py` membangun schema SQLite dari `Base.metadata` global lalu menghapus tabel yang tidak dipakai, yang merusak registry model produksi untuk sisa sesi pytest.

**FINAL AUTH CHECKPOINT (branch `final/auth-closeout`):** menutup `AUTH-003` s.d. `AUTH-011` pada level code + automated verification, lalu menghapus temporary `docs/TASK.md`.

- **Drift Alembic ditutup.** Migration `7a8b9c0d1e2f` menghapus unique constraint `admin_auth_tokens_token_hash_key` yang redundant: migration `5e6f708192a3` pernah membuat constraint table-level **dan** unique index `ix_admin_auth_tokens_token_hash` pada kolom yang sama, sementara model hanya mendeklarasikan `unique=True, index=True` yang di-render SQLAlchemy sebagai unique index. Uniqueness tetap ditegakkan unique index (bukti: insert duplikat ditolak `ix_admin_auth_tokens_token_hash`), tidak ada perubahan kolom/data, dan downgrade akan recreate constraint tersebut secara utuh. Ini mengikuti preseden repo `019c24190698_align_catalog_unique_metadata`.
- **Gap UI AUTH-010 ditutup** untuk enam payment admin surface + `createPaymentTalent` (lihat tabel `AUTH-010`).
- **Coverage matrix tidak bisa lagi diam-diam bocor:** `test_covered_matrix_matches_every_guarded_route` menelusuri router sungguhan, menemukan setiap handler yang memanggil shared guard, dan gagal bila `COVERED_MUTATIONS` menyimpang di kedua arah atau jumlahnya berubah.
- Bukti final: targeted Auth **261 passed**; full backend **1907 passed / 25 skipped / 0 failed**; modul concurrency PostgreSQL AUTH-011 (opt-in) **4 passed**; `alembic current` `7a8b9c0d1e2f (head)`; `alembic check` **No new upgrade operations detected**; fresh upgrade `base → head` PASS, `downgrade 6f708192a3b4` PASS, re-upgrade PASS; frontend `tsc`/lint/build PASS; deployment config validation PASS. Semua dijalankan pada disposable DEV/test database `viralinmas_test` (PostgreSQL 18.6 loopback, CI-parity role, reused). Production, VPS, dan live provider tidak disentuh.

**Manual owner verification yang benar-benar tidak dapat diotomasi** (dityerahkan satu kali di checkpoint ini): (1) delivery email auth sungguhan ke mailbox operator — suite hanya memakai fake provider; (2) rollout production verified-email OWNER login lewat flag `AUTH_OWNER_EMAIL_LOGIN_ENFORCED` — membutuhkan environment production yang tetap PARKED; (3) konfirmasi browser untuk prompt password OWNER pada enam payment admin page yang dikonversi di slice ini — repo tidak punya frontend test runner, hanya `tsc`/lint/build.

**Temuan di luar Auth (tidak diperbaiki, follow-up):** `alembic downgrade base` meninggalkan empat PostgreSQL ENUM type (`payment_channel_purpose`, `telegram_channel_access_type`, `payment_channel_status`, `broadcast_media_type`) karena fungsi downgrade-nya tidak men-drop type, sehingga siklus `downgrade base → upgrade head` gagal pada `CREATE TYPE ... already exists`. Pre-existing, tidak terkait Auth, dan hanya memengaruhi rollback total ke revisi pertama.

---

# E. Penguatan Operasional & Monitor Bot

| ID | Item | Status | Catatan |
|---|---|---|---|
| OPS-001 | Unified health/heartbeat model | DONE | HealthComponent upsert + bot heartbeat integration + summary API; service 34 PASS |
| OPS-002 | Alert severity model | DONE | INFO/WARNING/CRITICAL; fingerprint dedupe partial unique index; two-session race -> exactly one active alert on real PG |
| OPS-003 | Incident model | DONE | open/ack/resolved incl. explicit OPEN->RESOLVED, idempotent, no silent reopen, OWNER-only + audit |
| OPS-004 | Automated PostgreSQL backup | DONE | pg_dump custom-format CLI (dry-run default); SHA256 + credential-free manifest; exact configured/connected source identity guard; retention memakai timestamp canonical UTC dari backup key; production scheduler/cron NOT DEPLOYED |
| OPS-005 | Off-server backup | PROSES | FilesystemBackupProvider roundtrip upload/verify; delete refuses unmanaged keys; real Google Drive/cloud connector not implemented |
| OPS-006 | Restore drill | DONE | isolated pg_restore drill; failure/success checkpoint persisted; Docker optional, local PostgreSQL 18.4 binaries proven in P14; corrupt dump + data-bearing downgrade fail-closed |
| OPS-007 | Queue failure/dead-letter SOP | DONE | read-only QueueHealthSummary over telegram_actions/broadcast_jobs/expiry_notifications; ambiguous delivery evidence excluded from retryable |
| OPS-008 | Disk/memory/process monitoring | DONE | stdlib-only (shutil.disk_usage + /proc/meminfo/GlobalMemoryStatusEx, no psutil/shell); alert lifecycle bad->dedupe, healthy->resolve same fingerprint only |
| OPS-009 | TLS/domain expiry monitoring | DONE | stdlib ssl probe with verification ENABLED; network failure -> unhealthy + deduped alert; automated suite never touches public internet |
| OPS-010 | Release/version monitoring | DONE | APP_RELEASE_SHA/VERSION vs APP_RUNNING_*; DB revision dari alembic_version vs head dari migration metadata |
| MON-001 | Monitor Bot skeleton | DONE | config fail-closed `MONITOR_BOT_*` (token namespace sendiri), transport injectable (`TelegramMonitorTransport`), runner `scripts/run_monitor_bot.py` |
| MON-002 | `/status` | DONE | ringkasan overall/components/alert/incident/queue/backup/release dari existing services |
| MON-003 | `/bots` | DONE | reuse bot registry `list_bots`/`effective_bot_status`/`monitoring_summary` |
| MON-004 | `/alerts` | DONE | CRITICAL-first ordering + pagination `page_size` |
| MON-005 | `/queues` | DONE | reuse Phase 2C `collect_queue_metrics`; read-only, tanpa retry |
| MON-006 | `/backups` | DONE | reuse `list_backups`/`backup_to_data` fields |
| MON-007 | `/incidents` | DONE | open/ack list via `list_incidents` |
| MON-008 | Critical Telegram notification | DONE | dedupe durable `monitor_alert_deliveries`: SENT restart-safe tidak dikirim ulang, FAILED/AMBIGUOUS backoff, recovery tanpa flood; fake transport only, no live call |
| MON-009 | Alert acknowledgement | DONE | `/ack alert <id>` + `/ack incident <nomor>` reuse existing acknowledgement service (idempotent, audited atas AdminUser mapped, stale-mapping deny) |
| MON-010 | Remote destructive controls | PLANNING | Tidak ada di V1 |

---

# F. Website Publik / Storefront

| ID | Item | Status | Catatan |
|---|---|---|---|
| PUB-001 | Public information architecture | DONE | PUBLIC `/`, `/products`, `/products/[slug]` vs AUTH `/login` vs ADMIN `/admin/*` + redirect legacy eksplisit |
| PUB-002 | Brand/home page | DONE | SaaS style, tanpa klaim unsupported; browser QA desktop+mobile PASS |
| PUB-003 | Product catalog | DONE | Data-driven: `GET /api/v1/catalog/products` + index/detail; 7 tes baru PASS |
| PUB-004 | Payment Bot product page | DONE | `/products/payment-bot` data-driven (plans/capabilities/offers); order via Telegram, tanpa checkout palsu |
| PUB-005 | Public pricing (Payment Bot) | DONE | 6 harga terverifikasi via katalog; plan/capability comparison final tetap open decision |
| PUB-006 | Rental offer presentation | DONE | Hierarchy PRODUCT → PLAN → OFFER diperjelas; explainer Rental + `duration_days` kondisional; tanpa harga karangan/checkout |
| PUB-007 | Source purchase presentation | DONE | Explainer Beli Source sebagai opsi kepemilikan; tanpa licensing terms baru; regression 5 PASS + browser QA 23/23 |
| PUB-008 | Demo mode | DONE | `/demo` frontend-only synthetic: stat cards + transaksi + paket dummy, filter local-UI-only; nav/footer Demo + CTA payment-bot; tanpa admin API/mutation/login/DB/Telegram/gateway/secret; regression 4 PASS + browser QA 25/25 |
| PUB-009 | Public docs | DONE | `/docs` statis: mulai, katalog Product → Plan → Capability → Offer, Rental vs Source sebagai opsi, demo simulasi, order via Telegram; tanpa harga/licensing/internal/secret; regression + browser QA PASS |
| PUB-010 | FAQ | DONE | `/faq` 6 kategori (Umum, Produk & Plan, Rental, Beli Source, Demo, Pemesanan); hal belum final → "dikonfirmasi admin"; tanpa refund/SLA/legal karangan; regression 8 PASS + browser QA 35/35 |
| PUB-011 | Privacy/terms/legal | DONE | Public `/privacy`, `/terms`, `/refund-policy`, `/contact` implemented (LEGAL-001); RC01 storefront evidence: lint/TS PASS, production build 48/48, First Load 102 kB; no deploy/production claim |
| PUB-012 | Responsive/mobile QA | DONE | Public pages |

---

# G. Commerce & Portal Customer

| ID | Item | Status | Catatan |
|---|---|---|---|
| COM-001 | Customer domain terpisah | DONE | Tabel/model `customers` terpisah dari Payment Bot `users`; `telegram_user_id` BigInteger unik sebagai identitas stabil; migration `1ba8446c8519`; read service + admin API + UI read-only; tanpa login/checkout/order |
| COM-002 | Product | DONE | Definisi produk + admin CRUD/lifecycle OWNER via `/api/v1/catalog/manage` + `/admin/products` |
| COM-003 | ProductPlan | DONE | Capability-based + admin CRUD/sort/lifecycle via manage API + `/admin/products/[slug]`, `/admin/plans` |
| COM-004 | Capability | DONE | Stable feature ID (immutable key) + registry + plan assignment idempotent via manage API/UI |
| COM-005 | ProductOffer | DONE | RENTAL / SOURCE + admin CRUD/lifecycle via manage API/UI; nullable server-side price added by PUB-005 |
| COM-006 | Order/OrderItem | DONE | `commerce_orders` + `commerce_order_items` terpisah dari Payment Bot; quote snapshot immutable; integer IDR server-side; state machine DRAFT→AWAITING_PAYMENT/CANCELLED (tanpa PAID manual); idempotency request_id race-safe; migration `267bc76815de`; admin API/UI |
| COM-007 | Payment abstraction | DONE | Provider-neutral `CommercePayment` + Protocol/DTO/registry/service; read-only admin API/UI; tanpa PAID manual/gateway/webhook |
| COM-008 | Payment gateway adapter | PROSES | KlikQRIS tetap existing sandbox adapter (real create/status PENDING pernah terbukti). DOKU Checkout non-SNAP sandbox-only memakai signed HMAC-SHA256 create/status, server-side invoice/amount/idempotency, identity match, dan fail-closed response validation; automated local PASS. Production topology now reaches DOKU staging checkout: sandbox create works and QRIS + e-wallet are displayed. Real SUCCESS→verified PAID remains unproven; payment-bot untouched |
| COM-009 | Webhook signature/idempotency | PROSES | Endpoint publik `POST /api/v1/commerce/webhooks/doku` tetap POST-only, hidden from OpenAPI, signed non-SNAP, bounded, fail-closed, identity-checked, and durably idempotent by DOKU `Request-Id`; no public/manual mark-paid route. Automated local proof remains DONE (focused 83, regression 97, full backend 1556/20 skipped, disposable PostgreSQL concurrency and migration proof). Production split/API now exists and DOKU staging checkout is reachable, but a real DOKU `SUCCESS` notification reaching this webhook and producing canonical `PAID` is still NOT PROVEN. COM-009 therefore remains PROSES; fulfillment and Payment Bot remain separate |
| COM-010 | Purchase | PROSES | Public Checkout V1 is deployed on the split topology with Telegram customer session, server-derived ProductOffer price/snapshot, atomic/idempotent Order→Payment, server-selected `DOKU_CHECKOUT_SANDBOX`, persisted validated checkout URL, owned status API, and informational return page. Owner evidence: DOKU sandbox create works, staging checkout is reachable, QRIS + e-wallet are shown. Real SUCCESS→webhook→canonical PAID and fulfillment remain unproven/out of scope. Local evidence remains focused 181 + post-fix 112, full backend 1573/21 skipped, PostgreSQL race/Alembic proof, frontend lint/TS/build/browser PASS; Payment Bot untouched |
| COM-011 | License/delivery entitlement | DONE (LOCAL) | Canonical PAID SOURCE_CODE purchase → owned entitlement; portable composite UNIQUE/FK enforcement for order/customer/item/payment/purchase and entitlement↔release product-plan identity; defense-in-depth owned read/download chain; versioned sanitized artifact metadata + explicit grants; secure storage boundary fails closed; SQLite 28 + related regression 111 + PostgreSQL relational/race 2 + migration roundtrip/check PASS; no deploy/artifact/secret |
| COM-012 | Subscription | DONE (LOCAL) | Canonical PAID RENTAL → existing per-item `CommercePurchase` → opaque customer-owned `RentalEntitlement`; immutable server-side `duration_days` order snapshot, exact paid-time start/expiry, effective ACTIVE/EXPIRED reads without scheduler, composite purchase/customer/commerce-identity FKs + unique purchase grant, retry/concurrency-safe provider-neutral transaction; owned API + local `/app/rentals`; focused backend 87 + webhook 3 + PostgreSQL constraint/race 2, fresh upgrade/check/downgrade/re-upgrade, frontend lint/TS PASS; no provisioning, renewal, backfill guess, deploy, or production migration |
| COM-013 | Customer Telegram login request | DONE | Short-lived opaque challenge + start parameter |
| COM-014 | Customer session | DONE LOCAL | HttpOnly/SameSite customer session via verified exchange; production hardening PROSES |
| COM-015 | `/app` dashboard | PROSES | Shell + overview ada; belum DONE |
| COM-016 | Order/payment history | PROSES | Owned read list/detail ada; belum DONE |
| COM-017 | Purchase/download | PROSES | COM-011 adds customer-owned purchase/entitlement metadata UI and gated download boundary; real sanitized artifact storage/delivery remains undecided |
| COM-018 | Subscription view | PROSES | COM-012 adds local customer-owned `/app/rentals` active/expired view; public customer-portal deployment remains a separate decision |
| COM-019 | Customer support | PLANNING | Portal |
| COM-020 | Refund/cancel/expire lifecycle | PLANNING | State machine |

---

# H. Rental (commercial entitlement DONE LOCAL; RENT-002A DONE LOCAL; continuation PARKED)

| ID | Item | Status | Catatan |
|---|---|---|---|
| RENT-001 | BotDefinition / release model | DONE | Runtime metadata; corrected baseline: 1273 passed / 17 skipped with explicit test environment |
| RENT-002 | BotInstance | DONE | Customer/internal control-plane metadata; immutable key; Definition + optional matching Release; active/inactive; OWNER mutation / ADMIN read; migration `1e2f3a4b5c6d`; PG proof + regression + browser QA PASS; tanpa runtime/provisioning/token/secret |
| RENT-002A | RentalEntitlement → BotInstance identity link | DONE LOCAL | RENTAL-WEB-R02: canonical zero-or-one `BotInstance` per `RentalEntitlement`; nullable `rental_entitlement_id` + index + UNIQUE + single FK + composite entitlement/customer FK + ownership CHECK; idempotent create, fail-closed conflicting retry, deterministic/effective-expiry lookup, OWNER Web visibility; migration `e8d7c6b5a4f3` (parent `c8f3d2a5e1b7`). **Real PostgreSQL gate PASS** (PostgreSQL 18.6 loopback, disposable `viralinmas_r02_test`): 3 passed / 0 skipped, two-barrier concurrency race → exactly one canonical instance + one linkage + one `rental.bot_instance.link_entitlement` audit, losing session still usable, no duplicates/partial state; roundtrip `c8f3d2a5e1b7` → `e8d7c6b5a4f3` → `downgrade -1` → `upgrade head` → `alembic check` clean; live constraint enforcement proven by SQLSTATE + constraint name. Focused R02 65 passed / 0 skipped; full backend 1686 passed / 24 skipped. Test DB dropped after evidence capture. **Bukan provisioning** dan **bukan** production verification |
| RENT-003 | Version/release tracking | PLANNING | Upgrade safety |
| RENT-004 | Isolated instance provisioning | PLANNING | Preferred V1 |
| RENT-005 | Secure bot-token intake | PLANNING | Tidak plaintext setelah save |
| RENT-006 | Customer-safe configuration UI | PLANNING | Capability-driven |
| RENT-007 | Runtime start/stop/status | PLANNING | Guarded |
| RENT-008 | Subscription expiry/suspension | PLANNING | Automated state |
| RENT-009 | Fleet health integration | PLANNING | Monitor Bot |
| RENT-010 | First rental product: Payment Bot | PLANNING | Setelah foundation siap |

---

# I. Source Sale (purchase/delivery DONE LOCAL; continuation PARKED)

| ID | Item | Status | Catatan |
|---|---|---|---|
| SRC-001 | Sanitized release artifact process | PLANNING | No internal secret |
| SRC-002 | Release/version metadata | PLANNING | Auditable |
| SRC-003 | Source Purchase entity | PLANNING | Commerce |
| SRC-004 | License model | PLANNING | Terms belum diputuskan |
| SRC-005 | Download entitlement | PLANNING | Controlled delivery |
| SRC-006 | Re-download policy | PLANNING | Owner decision |
| SRC-007 | Support/update entitlement | PLANNING | Owner decision |
| SRC-008 | Artifact checksum | PLANNING | Integrity |

---

# J. Media Bot

| ID | Item | Status | Catatan |
|---|---|---|---|
| MEDIA-001 | Audit source Media Bot | PROSES | Bot belum siap; detailed product/integration audit masih diperlukan |
| MEDIA-002 | PRD khusus Media Bot | PLANNING | Setelah audit |
| MEDIA-003 | Deep-link media | PLANNING | Confirm from source |
| MEDIA-004 | Force subscribe | PLANNING | Confirm from source |
| MEDIA-005 | Channel management | PLANNING | Public/private |
| MEDIA-006 | Media/category CRUD | PLANNING | Confirm model |
| MEDIA-007 | Staged upload | PLANNING | Confirm flow |
| MEDIA-008 | Auto-post | PLANNING | Scheduler |
| MEDIA-009 | Caption/default caption | PLANNING | Management |
| MEDIA-010 | Broadcast | PLANNING | Management |
| MEDIA-011 | Auto-delete scheduler | PLANNING | Confirm behavior |
| MEDIA-012 | Activity log/statistics | PLANNING | Observability |
| MEDIA-013 | Platform commerce integration | PARKED | MEDIA → WEB PARKED sampai bot ready |

---

# K. Menfess Bot (bot belum siap; integrasi PARKED)

| ID | Item | Status | Catatan |
|---|---|---|---|
| MEN-001 | Dedicated Menfess PRD | PROSES | Bot belum siap; PRD tetap diperlukan sebelum perluasan produk |
| MEN-002 | Submission lifecycle | PLANNING | Menunggu PRD |
| MEN-003 | Moderation | PLANNING | Menunggu PRD |
| MEN-004 | Anti-spam/rate limit | PLANNING | Menunggu PRD |
| MEN-005 | Privacy/anonymity policy | PLANNING | Owner decision |
| MEN-006 | Token/credit/payment model | PLANNING | Owner decision |
| MEN-007 | Delivery/channel behavior | PLANNING | Menunggu PRD |
| MEN-008 | Admin controls | PLANNING | Menunggu PRD |
| MEN-009 | Analytics | PLANNING | Menunggu PRD |

---

# L. Keputusan Terbuka

- [ ] Nama plan final.
- [ ] Capability per plan.
- [ ] Pricing.
- [ ] Durasi rental.
- [ ] Source license terms.
- [ ] Source update/support duration.
- [ ] Payment gateway produksi (DOKU sandbox implemented; KlikQRIS sandbox existing; final production path/akses wajib diverifikasi; integrasi produksi dilarang sampai finalisasi).
- [ ] Refund/cancellation policy.
- [ ] Bot token onboarding UX.
- [ ] Model isolation rental setelah prototype pertama.
- [ ] Final legal/privacy/terms.
- [ ] Audit source Media Bot.
- [ ] PRD Menfess detail.

---

# M. Current Portfolio Checkpoint (ringkas; detail evidence di Git history / audits / CHANGELOG)

**Deployment:** contracts reconciled to owner-reported prod `main @ 0769c2f`, DB `c4a91f2e7b60` (local head `c8f3d2a5e1b7`): Netlify storefront + VPS Nginx→FastAPI + PM2 `viralinmas-api` / `viralinmas-login-bot`. Repo-only; no prod mutation.

**Commerce:** DOKU sandbox + staging checkout proven; real `SUCCESS`→webhook→`PAID` NOT PROVEN; COM-008/009/010 PROSES; COM-011/012 DONE LOCAL.

**Auth/Security:** DONE. WEB-AUTH-01 s.d. 10 merged ke `main`; Final Auth checkpoint menutup `AUTH-003` s.d. `AUTH-011` pada level code + automated verification, termasuk drift Alembic `admin_auth_tokens` dan gap UI re-auth pada payment admin surface. Tidak ada active task Auth; standing authorization merge Auth tidak otomatis berlaku untuk domain lain.

**PARKED:** MEDIA→WEB, MENFESS→WEB, RENTAL continuation, SOURCE continuation, production deploy + migration. Payment Bot UX/UI re-audit berjalan di luar repo ini.

**Latest Web checkpoint:** Final Auth closeout pada branch `final/auth-closeout` (base `e730941`, `auth: complete AUTH-011 customer telegram passwordless identity`). Alembic head `7a8b9c0d1e2f`. Sisa manual owner verification (auth email delivery sungguhan, rollout flag production, konfirmasi browser enam payment page) diserahkan satu kali; production tetap PARKED.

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
11. Workflow Git aktif: branch task non-main boleh dikerjakan/commit/push oleh GPT Chat/agent yang sudah diberi izin owner; PR tidak wajib. Merge/update `main`, tag/release, force-push/rewrite history, dan production tetap memerlukan approval owner eksplisit.
