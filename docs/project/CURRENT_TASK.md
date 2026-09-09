# VIRALINMAS — Current Task

Status: AKTIF
Terakhir diperbarui: 2026-09-10

## Fokus Saat Ini

Finalisasi dokumentasi utama dan verifikasi hasil migrasi Payment Bot ke Web Control Plane.

## Batch Aktif

### Batch 00-DOCS — Documentation Cleanup & PRD Baseline

Status: VERIFY

Tujuan:

- menetapkan Master PRD sebagai sumber utama arah produk;
- menetapkan Master Checklist sebagai sumber utama status implementasi;
- merapikan struktur dokumentasi;
- memindahkan dokumentasi lama ke archive;
- menghilangkan dokumen aktif yang redundant;
- memastikan README dan AGENTS menunjuk ke path dokumentasi baru;
- menggunakan Bahasa Indonesia untuk Master PRD dan Master Checklist.

## Source of Truth

Urutan acuan project:

1. keputusan terbaru owner;
2. `docs/prd/VIRALINMAS_MASTER_PRD.md`;
3. `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`;
4. `docs/project/CURRENT_TASK.md`;
5. `docs/project/DECISIONS.md`;
6. dokumentasi teknis;
7. source code dan automated test sebagai fakta implementasi;
8. dokumen dalam `docs/archive/` hanya sebagai referensi historis.

## Status Batch Sebelumnya

### Batch 01 — Transaction Decision Queue

Status: LOCAL PASS

Owner sudah melakukan local verification dan menyatakan batch lolos.

### Batch 02 — Transaction Decision Worker / Finalizer

Status: VERIFY

Implementasi sudah tersedia tetapi belum dinyatakan LOCAL PASS oleh owner.

Jangan melanjutkan fitur Payment Bot berikutnya sebelum Batch 02 selesai diverifikasi.

## Setelah Batch 00-DOCS

1. commit dokumentasi;
2. local smoke test Batch 02;
3. jika Batch 02 lolos, ubah status menjadi LOCAL PASS;
4. jalankan audit Antigravity;
5. tentukan apakah Transaction Recovery & Staging Harness menjadi batch berikutnya.

## Larangan

- jangan push production;
- jangan menyentuh production database;
- jangan menjalankan live Telegram side effect untuk pengujian tanpa environment khusus;
- jangan memperluas scope ke Public Web, Rental, Media Bot, Monitor Bot, atau Menfess sebelum dependency roadmap terpenuhi.