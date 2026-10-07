# PANDUAN DOKUMEN OWNER — VIRALINMAS WEB

Dokumen ini dibuat supaya OWNER tidak perlu membaca semua file teknis di repository.

## Yang perlu OWNER baca

Urutan paling sederhana:

1. **`docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`**
   - Untuk melihat keadaan project secara cepat.
   - Status OWNER hanya memakai: `DONE`, `PLAN`, `PARKIR`.
   - Tidak berisi riwayat test/commit panjang.

2. **`docs/CURRENT_TASK.md`**
   - Untuk melihat task yang sedang aktif sekarang.
   - Berisi tujuan, scope, yang sudah selesai, yang belum, blocker, branch, dan next action.
   - Tidak dipakai untuk menyimpan sejarah task lama.

3. **`docs/prd/VIRALINMAS_MASTER_PRD.md`**
   - Untuk melihat seluruh rencana produk dan seluruh daftar task.
   - Task yang sudah dikerjakan tetap dijelaskan isi hasilnya.
   - Task yang belum dikerjakan tetap tercatat agar arah project tidak hilang.

4. **`docs/tools-owner/START_HERE.md`**
   - Hanya dibuka saat setup PC baru, warnet, laptop teman, dependency, atau environment kerja.
   - Bukan file status project harian.

## Arti status

**Portfolio / Master Checklist tetap hanya tiga status OWNER:**
- `DONE` — scope produk/domain saat ini selesai sesuai batas yang dicatat.
- `PLAN` — backlog/arah produk belum selesai.
- `PARKIR` — OWNER sengaja menunda; jangan dieksekusi sampai dibuka lagi.

**Task eksekusi memakai lifecycle terpisah:**
- `BELUM` — siap dikerjakan.
- `PROSES` — sedang dikerjakan.
- `BLOCKED` — tertahan blocker nyata.
- `PARKIR` — task ditunda OWNER.
- `DONE` — implementation + required automated tests + affected docs/checklist + commit/merge/push `main` selesai.

Manual OWNER/staging bukan syarat default DONE untuk implementation task. Namun bila task memang **QA/staging/pre-deploy validation**, validation itu sendiri adalah acceptance dan wajib selesai sebelum task DONE.

Istilah seperti jumlah test, staging pass, production belum, unverified, atau merged tetap evidence/catatan, bukan status portfolio.

## Pembagian fungsi dokumen

```text
MASTER PRD
Apa saja yang ingin dibangun + detail setiap task + hasil task yang sudah selesai

        ↓

MASTER CHECKLIST
Ringkasan seluruh area: DONE / PLAN / PARKIR

        ↓

CURRENT TASK
Detail task yang sedang aktif sekarang

        ↓

Git / CHANGELOG / test / audit
Bukti teknis dan sejarah implementasi
```

## Dokumen yang biasanya tidak perlu OWNER baca

File di bawah ini terutama untuk agent/developer dan dibuka hanya jika dibutuhkan:

- `AGENTS.md`
- `docs/architecture/*`
- `docs/runbooks/*`
- `docs/audits/*`
- `docs/archive/*`
- `docs/project/*`
- file migration/test/source code

Bahasa file teknis boleh Indonesia atau Inggris selama kontraknya jelas dan konsisten.

## Hubungan dengan Notion

Rencana penggunaan Notion:

- Notion = **Owner Knowledge Hub** untuk membaca project, Product Areas, PRD ringkas, flow, task, dependency, dan recent changes.
- GitHub docs/source/tests = authority teknis/execution.
- Product Areas Notion untuk WEB memirror **existing Master Checklist IDs**; tidak membuat ID domain baru.
- Saat OWNER berkata “lanjut WEB”, GPT Chat/orchestrator boleh memilih existing `PLAN` scope yang paling ready dan membuat task eksekusi `VIR-WEB-###`; Work/Kilo tidak boleh mengarang task sendiri.
- Portfolio tetap memakai `DONE / PLAN / PARKIR`; task harian memakai `BELUM / PROSES / BLOCKED / PARKIR / DONE`.

## Aturan supaya docs tidak berantakan lagi

- Detail task aktif hanya di `CURRENT_TASK.md`.
- Status portfolio ringkas hanya di Master Checklist.
- Detail seluruh task dan hasil yang sudah dibangun ada di Master PRD.
- Riwayat commit/test panjang tidak ditaruh di Checklist.
- Bukti historis tetap aman di Git history, CHANGELOG, audit, dan test.
- Jangan membuat status baru untuk OWNER tanpa keputusan OWNER.
