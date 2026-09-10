# VIRALINMAS — Current Task

Status: AKTIF
Terakhir diperbarui: 2026-09-10

## Fokus Saat Ini

B03C+D Manual Transaction Recovery + OWNER API mencapai **CODED / LOCAL PASS
(automated)** pada 2026-09-10. Review dan test API lokal selesai; perubahan belum
di-commit/push. Checkpoint owner berikutnya adalah meninjau hasil batch ini,
kemudian B03E Disposable PostgreSQL Staging/E2E Harness.

Hasil: 47 test API baru lulus; suite transaction + regression terkait **139
passed, 3 warnings** (termasuk 46 test transaction yang sudah ada). PostgreSQL,
Telegram E2E, staging, dan production belum diverifikasi. Detail scope, file,
command, dan batas verifikasi:
[`BATCH_03CD_TRANSACTION_RECOVERY_AUDIT.md`](../audits/BATCH_03CD_TRANSACTION_RECOVERY_AUDIT.md).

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

Development tetap dilakukan lokal melalui VS Code. GitHub digunakan sebagai
remote development, backup history, dan continuity layer antar sesi.

`payment-bot` tetap menjadi baseline FINAL business logic Payment Bot.

`refactor-bot` tetap legacy/reference dan tidak dikembangkan untuk fitur baru.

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
- LOCAL-SMOKE: PASS — production worker menolak tanpa explicit flag dan tetap menolak SQLite/development runtime;
- E2E-STAGING: belum dilakukan;
- PRODUCTION: belum diverifikasi.

Batch 02 telah dinyatakan LOCAL PASS oleh owner. Staging Telegram E2E dan
production verification tetap belum dilakukan dan bukan bagian dari klaim LOCAL PASS.

## Checkpoint B03

### B03 — Transaction Recovery + Disposable Staging/E2E Harness

Status: IN PROGRESS; sub-batch dipisahkan berdasarkan hasil aktual.

| Sub-batch | Status |
|---|---|
| B03A ambiguous retry guard | DONE + PUSHED menurut handoff owner; commit `3d5cefa` tersedia lokal |
| B03B recovery readiness | DONE + PUSHED menurut handoff owner; commit `11c8e86` tersedia lokal |
| B03C+D manual recovery + OWNER API | CODED / LOCAL PASS (automated); belum commit/push, checkpoint owner pending |
| B03E disposable PostgreSQL staging/E2E | BELUM dijalankan |

B03C+D menyediakan `POST /api/v1/telegram-actions/{action_id}/transaction-recovery`:
OWNER, confirmation `RECOVER`, reason 3–500 karakter setelah trim, resolution
`DELIVERED`/`NOT_DELIVERED`. `DELIVERED` wajib ID pesan/chat berupa integer
positif asli. Request tidak valid 422; konflik recovery 409. Recovery dan audit
atomik; endpoint tidak memanggil Telegram. Finalisasi manual memakai checkpoint
dan satu permission claim tanpa resend atau perubahan attempt_count.

Bug request coercion ID telah ditutup; test membuktikan rollback setelah
recovery di-flush lalu INSERT audit gagal. Auth OWNER/ADMIN pada test API memakai
stub `get_current_admin` dengan `require_owner` asli; test tanpa login memakai
dependency auth asli. Login/session roundtrip belum menjadi klaim batch ini.

Next step B03E setelah checkpoint:

1. disposable PostgreSQL dengan data test untuk JSONB claim, row locks,
   concurrency, retry cap, dan crash recovery setelah claim finalisasi dikonsumsi;
2. dedicated test bot/user/group; tanpa database atau recipient production;
3. pertahankan semua production safety gates;
4. Telegram live hanya setelah checkpoint owner dan environment test khusus.

Git lokal: branch `main`, HEAD `11c8e86`; perubahan handoff dipertahankan, tidak
ada staging/commit/push. Virtualenv `backend/.venv` dibuat dengan
`--system-site-packages` karena virtualenv BE-DEV lama belum ditemukan; runtime
test memakai SQLite in-memory dan execution gates false. Ini belum membuktikan
reproducibility dependency pada virtualenv bersih.

## Larangan

- jangan deploy/push production tanpa approval owner;
- jangan menyentuh production database;
- jangan menampilkan atau mengubah credential/token production;
- jangan menjalankan Telegram live side effect untuk pengujian tanpa environment khusus;
- jangan memperluas scope ke Public Web, Rental, Media Bot, Monitor Bot, atau Menfess sebelum dependency roadmap terpenuhi.
