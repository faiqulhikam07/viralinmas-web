# VIRALINMAS — Current Task

Status: AKTIF
Terakhir diperbarui: 2026-09-11

## Fokus Saat Ini

B03 — Transaction Recovery + Disposable PostgreSQL Harness masih **IN PROGRESS**
pada tahap **B03F Telegram Staging / Non-Production E2E**.
B03F-1 berstatus **CODED / AUTOMATED TESTED / LOCAL PASS — OFFLINE /
NON-LIVE FOUNDATION** berdasarkan evidence owner: focused recovery environment
tests 2 passed, 1 warning; final combined offline suite 126 passed, 3 warnings;
`git diff --check` PASS. Telegram staging, production verification, dan
production enablement tetap BELUM. B04 belum dimulai.

B03C+D Manual Transaction Recovery + OWNER API sudah **DONE pada level LOCAL PASS
(automated)** dan sudah dipush pada commit `d8f6383`.

Normalisasi nama workspace lokal selesai pada 2026-09-11: canonical Payment
berada di `C:\dev-vir\payment-bot`, sedangkan repository Payment legacy disimpan
di `_archive/2026-09-11-normalization/`. Rename/transfer GitHub dan rename path
VPS belum dilakukan dan tetap memerlukan checkpoint owner terpisah.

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

1. Jalankan **B03F-2A — Verification first** dengan disposable PostgreSQL dan fake
   Telegram only: claim isolation production/staging, JSONB staging contract,
   real `SKIP LOCKED`, retry cap, crash-before/after-marker, exact DB boundary,
   deterministic target TOCTOU/concurrency, recovery saat execution flags disabled,
   dan zero Telegram mutation.
2. Jangan melakukan corrective source change pada awal B03F-2A. Jika verification
   membuktikan defect, buat batch **B03F-2B** untuk corrective source/policy.
3. Pertahankan jalur `APP_ENV=staging` dengan guard database/bot/user/chat/link,
   default non-live, dan contract recovery yang sama; jangan menyamarkan staging
   sebagai production atau mengubah production gates.
4. Actual Telegram E2E hanya setelah approval owner tersendiri; B04 belum dimulai.
   Git staging, commit, dan push tetap oleh owner setelah review.

## B03F Readiness Audit

- Audit source selesai; B03F-1 implementation ada tanpa request Telegram.
- Worker, enqueue, dan action validation kini memiliki contract staging eksplisit;
  manual recovery semantics tetap dipakai dan jalur production terpisah.
- Exact staging DB identity guard (host/port/database/role) sudah **IMPLEMENTED
  dan OFFLINE-TESTED** pada worker runtime verifier, tetapi belum dibuktikan
  terhadap disposable PostgreSQL B03F-2A. Queue/recovery API mutation boundary
  belum memiliki equivalent exact DB identity guard. Isolasi juga memerlukan
  allowlist bot, user, package/channel, dan link akses. Provisioning target:
  belum diverifikasi.
- No-resend ketika delivery ambiguous wajib dipertahankan; exactly-once delivery
  universal tidak diklaim. Crash sebelum delivery marker dan orphan personal
  invite perlu diuji/diselesaikan sebelum kasus terkait dijalankan live.
- Evidence owner 2026-09-11: focused recovery environment **2 passed, 1 warning**;
  final combined offline suite **126 passed, 3 warnings**; `git diff --check`
  PASS. Status B03F-1 adalah LOCAL PASS offline/non-live foundation, bukan staging
  E2E atau production verification.
- Test matrix, blockers, exact paths, command, dan acceptance criteria ada di audit B03F.

### B03F-1 Open gaps

- **Database isolation boundary:** exact staging DB identity guard
  (host/port/database/role) sudah **IMPLEMENTED dan OFFLINE-TESTED** pada worker
  runtime verifier, tetapi belum dibuktikan terhadap disposable PostgreSQL
  B03F-2A. Queue/recovery API mutation boundary belum memiliki equivalent exact DB
  identity guard.
- **Target TOCTOU:** drift sebelum validation sudah memiliki offline coverage;
  race validasi → commit → prepare/use access target belum dibuktikan dengan real
  PostgreSQL concurrency. Ini item B03F-2A.
- **Recovery liveness/policy:** staging recovery memakai validator yang mensyaratkan
  kedua execution flags aktif; perlu keputusan apakah owner boleh melakukan
  no-Telegram manual recovery setelah flags dimatikan.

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
- memastikan repository development aktif mengarah ke `viralinmas/viralinmas-web`.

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

`viralinmas/viralinmas-web`

Development dilakukan lokal melalui VS Code. GitHub digunakan sebagai remote
development, source history, backup history, dan continuity layer antar sesi.

`payment-bot` adalah canonical Payment Bot aktif dan tetap menjadi baseline FINAL
business logic Payment Bot. Snapshot legacy hanya digunakan dari `_archive/`
untuk audit/read-only bila diperlukan.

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
