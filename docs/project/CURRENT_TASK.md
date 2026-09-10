# VIRALINMAS — Current Task

Status: AKTIF
Terakhir diperbarui: 2026-09-10

## Fokus Saat Ini

Batch 02 Transaction Decision Worker / Finalizer sudah mencapai LOCAL PASS.
Fokus berikutnya adalah audit scope sebelum memulai B03 Transaction Recovery +
Disposable Staging/E2E Harness.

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

## Kandidat Batch Berikutnya

### B03 — Transaction Recovery + Disposable Staging/E2E Harness

Status: PLANNED

Sebelum coding:

1. audit recovery flow yang sudah ada;
2. pastikan tidak menghidupkan kembali recovery endpoint eksperimental yang ditolak;
3. definisikan owner-only/manual resolution untuk ambiguous Telegram delivery;
4. definisikan disposable PostgreSQL staging harness;
5. gunakan test bot/test user/test group saja;
6. jangan menggunakan recipient atau database production.

B03 belum dianggap aktif sampai scope audit selesai direview owner.

## Larangan

- jangan deploy/push production tanpa approval owner;
- jangan menyentuh production database;
- jangan menampilkan atau mengubah credential/token production;
- jangan menjalankan Telegram live side effect untuk pengujian tanpa environment khusus;
- jangan memperluas scope ke Public Web, Rental, Media Bot, Monitor Bot, atau Menfess sebelum dependency roadmap terpenuhi.
