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

## Arti status OWNER

Hanya tiga status yang dipakai di dokumen OWNER:

- `DONE` — scope task tersebut sudah selesai sesuai batas yang dicatat.
- `PLAN` — task akan dikerjakan, sedang dikerjakan, atau menunggu dependency/blocker.
- `PARKIR` — owner sengaja menunda task; jangan dikerjakan sampai owner membukanya lagi.

Istilah teknis seperti `automated tested`, `staging pass`, `production belum`, `unverified`, `merged`, atau jumlah test **bukan status OWNER**. Informasi itu ditulis sebagai catatan/batas/evidence bila memang penting.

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

- Notion = tempat OWNER melihat/mengatur task harian secara nyaman.
- GitHub docs = sumber detail produk, state repository, dan bukti implementasi.
- Notion tidak dipindai atau diubah otomatis hanya karena ada item planning.
- Task baru tetap berasal dari keputusan OWNER.
- Saat sinkronisasi Notion nanti dibuat, status owner tetap memakai `DONE`, `PLAN`, `PARKIR`.

## Aturan supaya docs tidak berantakan lagi

- Detail task aktif hanya di `CURRENT_TASK.md`.
- Status portfolio ringkas hanya di Master Checklist.
- Detail seluruh task dan hasil yang sudah dibangun ada di Master PRD.
- Riwayat commit/test panjang tidak ditaruh di Checklist.
- Bukti historis tetap aman di Git history, CHANGELOG, audit, dan test.
- Jangan membuat status baru untuk OWNER tanpa keputusan OWNER.
