# VIRALINMAS Project Context Documentation

Direktori ini berisi dokumentasi fondasi arsitektur, kebutuhan produk (PRD), panduan desain UI/UX, aturan keselamatan development, dan referensi skema database untuk ekosistem **VIRALINMAS**.

Dokumen-dokumen ini dirancang sebagai panduan referensi utama (*source of truth*) bagi developer maupun asisten AI dalam memahami konteks sistem secara menyeluruh.

---

## 📚 Daftar Dokumen Konteks

| Berkas | Deskripsi |
| :--- | :--- |
| **[`PRD.md`](./PRD.md)** | **Product Requirements Document:** Tujuan produk, persona pengguna, cakupan fitur (Epics), serta kebutuhan non-fungsional sistem. |
| **[`ARCHITECTURE.md`](./ARCHITECTURE.md)** | **System Architecture:** Diagram arsitektur sistem, interaksi komponen, alur data (sequence diagram), dan batasan jaringan dev/prod. |
| **[`DESIGN.md`](./DESIGN.md)** | **Design System & UI/UX:** Filosofi antarmuka, token warna, status badge, komponen standar layout, pola konfirmasi keamanan, dan peta rute halaman. |
| **[`RULES.md`](./RULES.md)** | **Development Rules & Safety Guidelines:** Aturan kerja developer, isolasi database, kebijakan retry Telegram, konvensi terminal, dan standar Git. |
| **[`SCHEMA.md`](./SCHEMA.md)** | **Database Schema Reference:** Diagram ERD, kamus data lengkap untuk seluruh tabel PostgreSQL, tipe data, foreign key, dan indeks. |

---

## 🎯 Cara Penggunaan Dokumen Ini

1. **Untuk Onboarding & Pengembangan Fitur Baru:**
   * Baca **`PRD.md`** untuk memahami *mengapa* dan *apa* yang sedang dibangun.
   * Rujuk **`ARCHITECTURE.md`** untuk memahami di layer mana kode baru akan ditempatkan.
   * Rujuk **`SCHEMA.md`** sebelum merancang model SQLAlchemy atau migrasi Alembic.
   * Terapkan pola UI dari **`DESIGN.md`** saat membuat halaman baru di Next.js.
2. **Sebelum Melakukan Commit & Deploy:**
   * Wajib memastikan perubahan kode mematuhi seluruh aturan keselamatan di **`RULES.md`**.
