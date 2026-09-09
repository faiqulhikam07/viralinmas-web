> **HISTORICAL DOCUMENT:** Dokumen ini dipertahankan untuk riwayat perencanaan. Source of truth terbaru adalah `README.md` dan `docs/MIGRATION_PARITY.md`.

# Product Requirement Document (PRD) – Development Snapshot

> [!WARNING]
> This file is *not* the master PRD. The official master PRD resides elsewhere and must not be modified. Treat this document as a **working draft** for the current development sprint. Any changes here should be reviewed before merging into the master.

## ✅ Sudah Selesai (Done)
- Backend dapat membaca `DATABASE_URL` dari `.env`.
- Owner `masvir` berhasil di‑seed; login dengan username/password berfungsi (200 response, session cookie set).
- Frontend dependencies ter‑install (`npm install`).
- Health endpoint mengembalikan status `ok` dan database `ok`.
- Skrip tes login (`login_test3.py`) berhasil.
- **Sidebar Redesign & Penataan Multi-Project**:
  - **Overview**: Dashboard Keseluruhan & Revenue Analytics.
  - **Kelola Bot Saya**: Pemisahan modul masing-masing bot internal (Bot Media, Bot Menfess dengan token, Bot Payment VIP Group) beserta Telegram Actions & Bot Blocklist.
  - **Payment Pusat (Central Billing Hub)**: Sentralisasi gateway pembayaran untuk semua kebutuhan (VIP group, token menfess, dan sewa bot). Dilengkapi menu Saluran Pembayaran (QRIS/E-Wallet), Pengaturan Gateway, Support/Klaim Manual, dan Antrean Broadcast.
  - **Jual & Sewa Bot (Marketplace)**: Manajemen paket sewa & beli source, lisensi aktif pelanggan, serta tombol langsung ke Toko Publik (`/store/payment-bot`) khusus calon pembeli/penyewa.
  - **Persiapan Multi-Project**: Slot standby untuk ekspansi project/bot baru di masa mendatang yang siap diarahkan owner.
  - **Sistem & Akses**: Manajemen akses khusus Owner (Admin Management, Audit Log, dan VS System Config).
- **Hapus Fitur Search Bar**: Sesuai permintaan pengguna, fitur search bar pada sidebar telah dihilangkan agar navigasi lebih bersih dan ringkas.
- **Penyelarasan Tema Gelap & Tipografi (Referensi Windmill Dashboard)**:
  - Seluruh layout dan halaman web diselaraskan ke tema dark (deep slate `#0b1120`, card surface `#1e293b`, borders `#334155`).
  - Tipografi dikecilkan dan dirapikan (judul proporsional 20-24px, stat numbers 20px, headers 16px) agar tidak kebesaran dan nyaman dilihat.
  - Stat cards di dashboard dilengkapi dengan icon badge berwarna (biru, hijau, merah, amber, ungu, teal) serta announcement banner bergaya modern.
- **Revamp Toko Publik Jual/Sewa Bot (/store/payment-bot)**:
  - Tampilan publik mandiri tanpa sidebar admin (khusus untuk calon penyewa/pembeli bot).
  - Tema dark elegan selaras dengan identitas brand VIRALINMAS.
  - Tipografi proporsional dan bersih (menggantikan font raksasa sebelumnya).
  - 4 Benefit Card Kepercayaan: Setup Instan, Auto QRIS & DANA, Server 24/7, Full Bantuan Owner.
  - Pilihan paket interaktif (Rental 30 Hari vs Beli Source Code) untuk plan Basic, Pro, dan Ultimate.
  - Sticky Bar Pemesanan di bagian bawah dengan tombol langsung ke Telegram Admin/Owner beserta format pesan otomatis.
  - FAQ interaktif menjawab pertanyaan umum seputar sewa bot dan source code.



## ⏳ Sedang Dikerjakan (In Progress)
- **Restart backend** setelah perubahan konfigurasi (dilakukan).  
- **Setup CI/CD** (GitHub Actions) – lint, test, Docker build masih direncanakan.
- **Penambahan skrip `add_owner`** untuk men‑seed Owner baru melalui CLI (draft selesai, tinggal commit).
- **Integrasi Google OAuth** – konsep sudah dirancang, implementasi akan datang pada sprint berikutnya.
- Frontend development server berjalan pada http://localhost:3000
## 📋 Belum Dimulai / Pending
- **Google / Email login** (OAuth2, email verification).
- **Docker & docker‑compose** untuk lingkungan local/production.
- **Keamanan**: secret management, HTTPS, CSP, rate‑limit, audit‑log hardening.
- **Payment bot webhook** dan UI pembayaran.
- **End‑to‑end testing** (Playwright / Cypress).
- **Monitoring & Logging** (Prometheus, Grafana, Cloud Logging).
- **UI/UX refinements**: dark‑mode, responsive design, chart visualisations.

## 💡 Saran Fitur & Perbaikan
1. **Google OAuth login** – gunakan `Authlib` atau `fastapi-users[google]`; simpan client secret di secret manager.
2. **Reset password via email** – integrasikan SendGrid atau Gmail API.
3. **Role‑based access control** – perpanjang `rbac` untuk admin vs owner vs user.
4. **Dockerize** seluruh stack; buat `docker-compose.yml` yang menyertakan PostgreSQL, backend, frontend.
5. **CI/CD pipeline** – lint (`ruff`), unit‑test (`pytest`), security scan (`bandit`), dan build image.
6. **Security hardening** – gunakan `HTTPS` (Let’s Encrypt) pada produksi, aktifkan `SameSite=Strict` untuk cookie, tambahkan CSP header.
7. **Audit Log** – tingkatkan detail (IP, user‑agent, action).
8. **Feature toggle** – gunakan environment flag untuk mengaktifkan/menonaktifkan fitur (mis. payment).

## 📁 File Struktur yang Direkomendasikan
```
viralinmas-web/
├─ backend/
│  ├─ .env            # hanya di local, tidak di repo
│  ├─ app/
│  │  ├─ core/
│  │  ├─ api/
│  │  └─ services/
│  ├─ scripts/
│  │  ├─ seed_dev_owner.py
│  │  └─ add_owner.py   # <‑ baru
│  └─ Dockerfile
├─ frontend/
│  ├─ pages/
│  ├─ components/
│  └─ Dockerfile
├─ docker-compose.yml   # <‑ baru
├─ .github/
│  └─ workflows/
│     └─ ci.yml
└─ PRD_development.md   # <‑ ini
```

## ⚠️ Peringatan Penting
- **Jangan pernah commit file `.env` atau credential Google OAuth ke repo.** Selalu gunakan *GitHub Secrets* atau *Secret Manager* untuk penyimpanan.
- **Master PRD** berada di lokasi terpisah (mis. di Google Drive atau Confluence). Pastikan semua tim mengacu pada master PRD untuk keputusan produk final.
- Perubahan pada skema database harus melalui **Alembic migration** dan **review** sebelum dipush ke production.

---

Jika ada bagian yang ingin Anda perbaharui atau tambahkan, beri tahu saya dan saya akan memperbarui file ini.
