# CURRENT TASK — WEB

## Status Owner

`PLAN`

## Task Aktif

**Rapikan dokumentasi WEB agar mudah dibaca OWNER.**

Tujuan task ini:

- OWNER cukup membaca sedikit dokumen utama;
- status OWNER hanya `DONE`, `PLAN`, `PARKIR`;
- Master Checklist menjadi ringkasan project, bukan log teknis;
- Master PRD berisi seluruh task + detail apa yang sudah dibangun;
- Current Task hanya berisi task aktif sekarang;
- detail test/commit/history tetap disimpan di Git, CHANGELOG, test, atau audit docs;
- Notion belum dipindai/diubah pada task ini.

## Branch

`docs/owner-readable-project-docs`

Base saat branch dibuat:

`main @ e6714008ccf2dc43a06b541ecb1b9b67fccdc726`

## Yang Sudah Dikerjakan di Branch Ini

- Membuat `docs/OWNER_GUIDE.md` sebagai peta dokumen untuk OWNER.
- Menyederhanakan `VIRALINMAS_MASTER_CHECKLIST.md` menjadi dashboard status `DONE / PLAN / PARKIR`.
- Menulis ulang `VIRALINMAS_MASTER_PRD.md` dalam Bahasa Indonesia yang lebih mudah dibaca.
- Memindahkan detail task/hasil implementasi ke PRD agar Checklist tidak penuh log teknis.
- Menyederhanakan `CURRENT_TASK.md` menjadi hanya task aktif.

## Yang Belum

- Review OWNER di GitHub.
- Koreksi wording/status jika OWNER menemukan bagian yang kurang tepat.
- Update aturan agent (`AGENTS.md`) bila OWNER menyetujui format baru, supaya agent tidak mengembalikan status lama seperti `DONE LOCAL / PROSES / PLANNING` ke dokumen owner.
- Keputusan merge ke `main` setelah review OWNER.

## Catatan Task Lain

Payment Gateway Commerce tetap `PLAN` dan tidak disentuh oleh task docs ini.

Branch gateway yang masih dipertahankan:

`feat/commerce-klikqris-mypg`

State owner-level:

- code/automated PostgreSQL validation sudah kuat;
- real KlikQRIS MY PG sandbox E2E belum selesai;
- menunggu kejelasan provider/credential/callback environment;
- belum merge ke `main`.

Rental, Source continuation, MEDIA→WEB, MENFESS→WEB, production deploy/migration tetap `PARKIR` sampai owner membuka kembali scope terkait.

## Batas Task

Task ini hanya dokumentasi repository WEB.

Tidak menyentuh:

- source feature/backend/frontend;
- PAYMENT repo;
- MEDIA repo;
- MENFESS repo;
- POSTX repo;
- Notion;
- VPS/production;
- database production;
- provider/payment live.

## Next Action

**OWNER review branch ini langsung di GitHub.**

Jika ada bagian salah atau tidak cocok, revisi dilakukan di branch yang sama. `main` tetap seperti sebelum perubahan sampai OWNER menyetujui merge.
