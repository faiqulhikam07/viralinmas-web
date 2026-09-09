---

## 2026-09-10 — Master PRD Menjadi Acuan Utama Platform

Keputusan:

`docs/prd/VIRALINMAS_MASTER_PRD.md` menjadi sumber utama arah produk, ruang lingkup, roadmap, dan arsitektur tingkat tinggi VIRALINMAS.

Alasan:

Project sudah berkembang dari migrasi Payment Bot menjadi rencana platform yang mencakup Web Control Plane, Public Website, Customer Portal, Rental Bot, Source Sale, Monitor Bot, Media Bot, Menfess, dan produk bot berikutnya.

---

## 2026-09-10 — Living Checklist Menjadi Acuan Progress

Keputusan:

`docs/prd/VIRALINMAS_MASTER_CHECKLIST.md` menjadi sumber utama status pekerjaan.

Status harus dibedakan menjadi:

- direncanakan;
- coded;
- automated tested;
- local smoke passed;
- staging passed;
- production verified.

Fitur tidak boleh dinyatakan selesai hanya karena source code sudah dibuat.

---

## 2026-09-10 — Bahasa Dokumentasi Utama

Keputusan:

Master PRD, Master Checklist, Current Task, dan audit batch menggunakan Bahasa Indonesia.

Istilah teknis, identifier code, endpoint, tabel database, nama class/function, command, serta terminology framework boleh tetap menggunakan Bahasa Inggris.

---

## 2026-09-10 — Struktur Dokumentasi

Dokumentasi aktif dikelompokkan menjadi:

- `docs/prd/`
- `docs/architecture/`
- `docs/design/`
- `docs/project/`
- `docs/audits/`

Dokumen lama atau superseded ditempatkan di:

- `docs/archive/legacy/`
- `docs/archive/superseded/`

Isi `docs/archive/` bukan source of truth aktif.

---

## 2026-09-10 — Payment Bot Tetap Menjadi Business Logic Baseline

Keputusan:

`payment-bot` tetap menjadi referensi final perilaku bisnis Payment Bot selama proses migrasi owner management ke `viralinmas-web`.

`refactor-bot` bersifat legacy/reference only dan tidak digunakan untuk pengembangan fitur baru.