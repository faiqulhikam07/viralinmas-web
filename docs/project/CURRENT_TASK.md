# VIRALINMAS ? Current Task

Status: AKTIF
Terakhir diperbarui: 2026-09-10

## Fokus Saat Ini

Finalisasi konsistensi dokumentasi setelah aktivasi GitHub development remote
dan verifikasi Batch 02 Transaction Decision Worker / Finalizer.

## Batch Aktif

### Batch 00-DOCS ? Documentation Cleanup & PRD Baseline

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

### Batch 01 ? Transaction Decision Queue

Status: LOCAL PASS

Owner sudah melakukan local verification dan menyatakan batch lolos.

### Batch 02 ? Transaction Decision Worker / Finalizer

Status: VERIFY

Status verifikasi aktual:

- CODED;
- targeted automated test: 18 passed;
- related regression test: 54 passed;
- `git diff --check`: clean;
- LOCAL-SMOKE: pending;
- E2E-STAGING: belum dilakukan;
- PRODUCTION: belum diverifikasi.

Batch 02 belum boleh disebut LOCAL PASS atau DONE sampai local smoke benar-benar
dijalankan dan dinyatakan lolos oleh owner.

## Setelah Batch 00-DOCS

1. final review diff dokumentasi;
2. jika konsisten, tandai Batch 00-DOCS selesai;
3. lakukan local smoke Batch 02;
4. jika local smoke lolos, update status Batch 02 sesuai level verifikasi nyata;
5. audit scope B03;
6. baru mulai `B03 ? Transaction Recovery + Disposable Staging/E2E Harness`.

## Larangan

- jangan deploy/push production tanpa approval owner;
- jangan menyentuh production database;
- jangan menampilkan atau mengubah credential/token production;
- jangan menjalankan Telegram live side effect untuk pengujian tanpa environment khusus;
- jangan memperluas scope ke Public Web, Rental, Media Bot, Monitor Bot, atau Menfess sebelum dependency roadmap terpenuhi.
