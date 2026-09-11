# VIRALINMAS — Current Task

Status: AKTIF
Terakhir diperbarui: 2026-09-11

## Fokus Saat Ini

B03 — Transaction Recovery + Disposable PostgreSQL Harness masih **IN PROGRESS**
pada tahap **B03F Telegram Staging / Non-Production E2E**.
B03F-2A berstatus **LOCAL PASS / REAL POSTGRESQL VERIFIED**. Verifikasi awal
menghasilkan **15 passed, 1 skipped**; satu-satunya skip adalah coverage TOCTOU
yang sengaja ditunda ke B03F-2B.

B03F-2B berstatus **CODED / AUTOMATED TESTED / LOCAL PASS** pada commit
`a182140` (`fix(payment): close staging target TOCTOU gap`). Defect dibuktikan
test-first dengan hasil sebelum fix `DID NOT RAISE
PaymentTransactionWorkerSafetyError`: bundle setelah commit terbukti stale.
State PostgreSQL terbaru sekarang di-reload, di-lock, dan divalidasi ulang
sebelum Telegram prepare/use.

B03F-2B.1 menutup liveness gap yang ditemukan saat post-patch review. Kegagalan
staging sebelum delivery sebelumnya mengembalikan transaction ke `pending`,
tetapi membiarkan action `processing`. Action sekarang dilepas ke state kanonis
`planned`, lock fields dibersihkan, dan `attempt_count` dipertahankan. Test
membuktikan action yang sama dapat di-claim kembali dan retry menaikkan
`attempt_count` secara normal.

Final local gates: staging PostgreSQL **16 passed**; staging E2E offline
**29 passed**; related transaction/recovery **93 passed**; total unique gate
tests **138 passed, 0 failed, 0 skipped**; `git diff --check` PASS. Actual
Telegram staging/live dan production verification tetap **BELUM**. B04 belum
dimulai.

B03C+D Manual Transaction Recovery + OWNER API sudah **DONE pada level LOCAL PASS
(automated)** dan sudah dipush pada commit `d8f6383`.

Penamaan canonical project:

- GitHub web: `faiqulhikam07/viralinmas-web`;
- local web: `C:\dev-vir\viralinmas-web`;
- future VPS web path: `/root/viralinmas/viralinmas-web`;
- canonical Payment GitHub: `faiqulhikam07/payment-bot`;
- canonical Payment VPS path: `/root/viralinmas/payment-bot`.

B03E Disposable PostgreSQL Recovery Harness **DONE pada level LOCAL PASS**
berdasarkan PostgreSQL nyata lokal yang disposable, setelah B03E-1D menutup
liveness gap stale manual-finalization reclaim.

Bukti verifikasi B03E:

- PostgreSQL disposable: `postgres:16-alpine`;
- target lokal: `127.0.0.1:55432`;
- database khusus test: `viralinmas_b03e_test`;
- Alembic: `8e2f91c6b4a0 (head)`;
- Gate 1 JSONB claim: PASS;
- Gate 2 `FOR UPDATE SKIP LOCKED`: PASS;
- Gate 3 retry-cap manual finalization: PASS;
- Gate 4 Safety: PASS;
- Gate 4 Liveness: PASS setelah corrective microbatch B03E-1D;
- full B03E PostgreSQL suite: **9 passed, 1 warning**;
- related transaction/recovery regression: **93 passed, 3 warnings**;
- `git diff --check`: clean;
- Telegram live/staging/production: **BELUM diverifikasi**.

Implementasi B03E sudah berada pada commit `fcc4b2e`; B03C+D (`d8f6383`) dan
B03E tercakup dalam referensi `origin/main`. Fresh-PC local development setup
sudah **LOCAL PASS** berdasarkan konfirmasi owner 2026-09-11.

## Immediate Next Step

1. Jalankan **B03F actual Telegram staging E2E / owner-approved live staging
   verification** sebelum B04.
2. Pertahankan jalur `APP_ENV=staging` dengan guard database/bot/user/chat/link,
   default non-live, dan contract recovery yang sama; jangan menyamarkan staging
   sebagai production atau mengubah production gates.
3. Actual Telegram request hanya boleh dilakukan setelah approval owner
   tersendiri. Production verification tetap batch terpisah dan **BELUM**.
4. B04 belum dimulai. Git staging, commit, dan push tetap oleh owner setelah
   review.

## B03F Readiness Audit

- **B03F-2A — LOCAL PASS / REAL POSTGRESQL VERIFIED.** Initial verification:
  **15 passed, 1 skipped**. Skip tunggal adalah deterministic TOCTOU coverage yang
  sengaja dipindahkan ke B03F-2B.
- **B03F-2B — CODED / AUTOMATED TESTED / LOCAL PASS.** Test-first membuktikan
  stale bundle pada boundary validation → commit → prepare/use. Sebelum fix,
  expected safety exception menghasilkan `DID NOT RAISE
  PaymentTransactionWorkerSafetyError`. Fix me-reload dan me-lock action,
  transaction, transaction items, dan package dari PostgreSQL, kemudian
  mengulang snapshot serta staging-target validation sebelum prepare/use.
- **B03F-2B.1 — CODED / AUTOMATED TESTED / LOCAL PASS.** Review menemukan action
  pre-delivery tetap `processing` setelah TOCTOU rejection. Fix mengembalikan
  transaction ke `pending`, action ke `planned`, membersihkan `locked_by`,
  `locked_at`, `processed_at`, dan `next_attempt_at`, serta mempertahankan
  `attempt_count`. Regression mengembalikan target ke allowlist lalu membuktikan
  action yang sama dapat di-claim; claim berikutnya menaikkan attempt secara normal.
- Safety invariant terjaga: tidak ada `delivery_started_at`, tidak ada
  `delivery_checkpoint`, serta zero `send_message` dan zero
  `create_chat_invite_link` pada TOCTOU rejection.
- Final local gates: PostgreSQL **16 passed**; staging E2E offline **29 passed**;
  related transaction/recovery **93 passed**; total **138 passed, 0 failed,
  0 skipped**; `git diff --check` PASS.
- Commit implementation: `a182140` (`fix(payment): close staging target TOCTOU gap`).
- Actual Telegram staging/live belum dijalankan. Production belum diverifikasi.

### B03F Open gaps

- **Actual Telegram staging E2E / owner-approved live staging verification:**
  **BELUM** dan merupakan next step sebelum B04.
- **Production verification:** **BELUM** dan tidak boleh disimpulkan dari local
  PostgreSQL maupun offline staging gates.
- B03 tidak boleh ditandai selesai sampai acceptance plan untuk actual Telegram
  staging E2E terpenuhi.

## Baseline Dokumentasi

### Batch 00-DOCS — Documentation Cleanup & PRD Baseline

Status: DONE

Tujuan:

- menetapkan Master PRD sebagai sumber utama arah produk;
- menetapkan Master Checklist sebagai sumber utama status implementasi;
- merapikan struktur dokumentasi;
- memindahkan dokumentasi lama ke archive;
- menghilangkan referensi aktif yang redundant/stale;
- memastikan README dan AGENTS memakai source of truth terbaru;
- memastikan repository development aktif mengarah ke
  `faiqulhikam07/viralinmas-web`.

Batch 00 telah melalui final review dokumentasi dan konsistensi source of truth
telah dirapikan.

## Source of Truth

Urutan acuan project:

1. keputusan terbaru owner;
2. `docs/prd/VIRALINMAS_MASTER_PRD.md`;
3. `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`;
4. `docs/project/CURRENT_TASK.md`;
5. `docs/project/DECISIONS.md`;
6. `docs/project/MIGRATION_PARITY.md`;
7. dokumentasi teknis terkait;
8. source code + automated test sebagai fakta implementasi aktual;
9. `docs/archive/` hanya sebagai referensi historis.

## Repository Development

Repository aktif:

`faiqulhikam07/viralinmas-web`

Workspace lokal aktif:

`C:\dev-vir\viralinmas-web`

Future VPS web path:

`/root/viralinmas/viralinmas-web`

Development dilakukan lokal melalui VS Code. GitHub digunakan sebagai remote
development, source history, backup history, dan continuity layer antar sesi.

Canonical Payment adalah `faiqulhikam07/payment-bot` dengan VPS path
`/root/viralinmas/payment-bot`, dan tetap menjadi baseline FINAL business logic
Payment Bot. Snapshot legacy hanya digunakan dari `_archive/` untuk
audit/read-only bila diperlukan.

## Status Batch Sebelumnya

### Batch 01 — Transaction Decision Queue

Status: LOCAL PASS

Owner sudah melakukan local verification dan menyatakan batch lolos.

### Batch 02 — Transaction Decision Worker / Finalizer

Status: LOCAL PASS

Status verifikasi aktual:

- CODED;
- targeted automated test: 18 passed;
- related regression test: 54 passed;
- `git diff --check`: clean;
- LOCAL-SMOKE: PASS — production worker menolak tanpa explicit flag dan tetap
  menolak SQLite/development runtime;
- E2E-STAGING: belum dilakukan;
- PRODUCTION: belum diverifikasi.

### B03A — Ambiguous Retry Guard

Status: DONE + PUSHED

Commit: `3d5cefa`.

### B03B — Transaction Recovery Readiness

Status: DONE + PUSHED

Commit: `11c8e86`.

### B03C+D — Manual Transaction Recovery + OWNER API

Status: DONE pada level LOCAL PASS (automated) + PUSHED

Commit: `d8f6383`.

Endpoint OWNER:
`POST /api/v1/telegram-actions/{action_id}/transaction-recovery`.

Recovery `DELIVERED` membentuk durable manual delivery checkpoint dan
finalization permission tanpa Telegram resend. Recovery `NOT_DELIVERED` hanya
boleh kembali ke retry-safe path sebelum retry cap.

Telegram staging/live/production tetap belum diklaim.

## Checkpoint B03E

Implementasi: commit `fcc4b2e`. Status: **DONE / CODED / AUTOMATED TESTED / LOCAL PASS**
untuk disposable PostgreSQL recovery harness. Hasil test berikut merupakan
evidence historical audit B03E; PostgreSQL suite tidak diulang pada audit B03F.

### B03E-1A — Disposable PostgreSQL + Alembic + Gate 1

Status: LOCAL PASS

- PostgreSQL 16 disposable dan database test khusus;
- Alembic upgrade sampai head;
- fail-closed PostgreSQL safety guard;
- real PostgreSQL JSONB claim;
- retry-cap negative claim guard.

### B03E-1B — PostgreSQL Row Locking

Status: LOCAL PASS

Real PostgreSQL membuktikan `FOR UPDATE SKIP LOCKED`:

- dua row eligible dapat di-claim worker berbeda tanpa double claim;
- satu row tidak dapat di-claim dua worker bersamaan.

### B03E-1C — Retry Cap + Crash Semantics

Status: LOCAL PASS

- manual finalization pada retry cap tidak menambah attempt;
- Telegram client tidak dipanggil ketika checkpoint delivery sudah ada;
- crash sebelum claim commit dapat rollback dan reclaim;
- crash setelah claim commit terbukti fail-safe;
- stale diagnostic membuktikan generic recovery tidak melakukan Telegram resend.

### B03E-1D — Stale Manual-Finalization Reclaim

Status: LOCAL PASS

Real PostgreSQL awalnya mereproduksi liveness gap:

`processing + retry cap + manual recovery delivery checkpoint + stale lock`
tidak dapat di-claim kembali.

Corrective microbatch mengizinkan reclaim **finalization-only** untuk state
tersebut tanpa:

- mengurangi `attempt_count`;
- menghidupkan kembali `manual_finalization_pending`;
- membuka generic retry;
- memberikan Telegram delivery attempt baru.

Setelah fix:

- Gate 4 Safety: PASS;
- Gate 4 Liveness: PASS;
- full PostgreSQL suite: 9 passed;
- related regression: 93 passed.

## Owner Workflow — Chat / Work / VS Code

Dokumen prompt paten:
`docs/tools-owner/CHAT_WORK_PROMPTS.md`.

Ringkas:

- **GPT Chat** = Technical Lead / Orchestrator / Reviewer.
  Chat menentukan scope, menganalisis source/output, memberi command
  PowerShell siap copas, dan memutuskan checkpoint berdasarkan evidence.
- **GPT Work** = Local Executor.
  Work membaca repo lokal, mengedit file dalam batch yang sudah jelas,
  menjalankan test/diff-check, lalu mengembalikan evidence. Work berhenti
  sebelum commit/push kecuali owner memberi instruksi eksplisit.
- **VS Code / Owner** = terminal, manual review, staging, commit, push.
- **GitHub** = source history + remote checkpoint + continuity.

Jika Work tersedia, gunakan untuk eksekusi lokal yang sudah memiliki scope dan
acceptance criteria. Jika Work sedang limit/tidak tersedia, lanjutkan dengan
GPT Chat + VS Code tanpa mengubah workflow safety.

## Fresh PC / Warnet Validation

Dokumen bootstrap:
`docs/tools-owner/START_HERE.md`.

Status: **LOCAL PASS**, dikonfirmasi owner 2026-09-11:

- PostgreSQL lokal berjalan dan database `viralinmas_dev` tersedia;
- Alembic upgrade head berhasil;
- DEV owner berhasil di-seed;
- backend dan frontend dapat dijalankan;
- DEV login berhasil;
- repository lokal dapat diakses.

Validasi ini membuktikan setup development lokal. Telegram staging tetap
**BELUM** dan production verification tetap **BELUM**.

## Larangan

- jangan deploy/push production tanpa approval owner;
- jangan menyentuh production database;
- jangan menampilkan atau mengubah credential/token production;
- jangan menjalankan Telegram live side effect untuk pengujian tanpa environment khusus;
- jangan menggunakan `git add .`;
- jangan menyatakan DONE/STAGING/PRODUCTION tanpa evidence;
- jangan memperluas scope ke Public Web, Rental, Media Bot, Monitor Bot, atau
  Menfess sebelum dependency roadmap terpenuhi.
