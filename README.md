# VIRALINMAS Web — Internal Control Plane

Management and control plane internal untuk ekosistem monetisasi & otomasi Telegram VIP **VIRALINMAS**.

Repository ini bertindak sebagai pusat kendali (*single source of truth*) untuk manajemen langganan VIP, verifikasi pembayaran, tiket bantuan, channel membership, antrean aksi Telegram, dan pengiriman broadcast massal yang aman.

---

## 🚀 Ringkasan Status Proyek

* **Branch Utama:** `main` (sinkron dengan commit terbaru)
* **Status Pengujian:** `165 passed` (100% backend test pass) | frontend build pass
* **Target Domain:** `https://viralinmas.biz.id`
* **Status VPS (Domainesia):**
  * `payment-bot`: **ONLINE** (berjalan mandiri di VPS 1GB via PM2)
  * `viralinmas-api` & `viralinmas-web`: **OFF / PAUSED** (menunggu upgrade paket VPS ke 4GB RAM)
* **Fase Aktif:** **Web 1.0I — Persiapan Upgrade VPS 4GB & Rollout Web**

---

## 📋 Master Checklist & Roadmap

Dokumen ini berfungsi sebagai checklist tunggal menggantikan Google Drive. Status diperbarui secara berkala di repositori ini.

### 🟢 Fase 1: Fondasi Arsitektur & Keamanan (Selesai)
- [x] **Web 1.0A — Foundation:** Setup FastAPI backend, Next.js frontend, PostgreSQL Docker Compose DEV, endpoint health check standard.
- [x] **Web 1.0B — Auth & Security:** Sistem login sesi aman (cookie HTTP-only), RBAC (Owner & Admin), audit logging untuk setiap tindakan sensitif.
- [x] **Web 1.0C — Overview & Bot Registry:** Dashboard ringkasan ekosistem, monitoring status dan health Telegram bot.
- [x] **Web 1.0D — User Management & Blocklist:** Manajemen data pelanggan Telegram, proteksi bot blocklist dari spammer.

### 🟢 Fase 2: Operasional Pembayaran & Membership (Selesai)
- [x] **Web 1.0E — Transaksi & Outbox:** Monitoring transaksi masuk, audit status, integrasi single source of truth database.
- [x] **Web 1.0F — VIP & Entitlements:** Manajemen paket VIP, masa aktif member (*entitlement*), integrasi channel/group Telegram, konfigurasi VS, dan personal invite link anti-bocor.
- [x] **Web 1.0G — Klaim Manual & Support Inbox:** Penanganan manual sale / manual claim, serta antarmuka tiket bantuan pengguna.

### 🟢 Fase 3: Hardening Broadcast & Worker Resilient (Selesai)
- [x] **Batch 1 — Guarded Telegram Broadcast Sender:** Dual live gate (production execution toggle & staging user filter).
- [x] **Batch 2 — Resilient Worker:** Worker latar belakang yang toleran terhadap rate-limit (HTTP 429 backoff).
- [x] **Batch 3 — Staging Recipient Isolation:** Isolasi target broadcast pada lingkungan non-production.
- [x] **Batch 4 — Ambiguous Retry Prevention:** Penanganan network timeout/error agar tidak mengirim pesan duplikat ke pelanggan.
- [x] **Batch 5A — Broadcast Dispatch Gate:** Job yang dibuat tidak langsung jalan (status `planned`); wajib dispatch eksplisit dengan konfirmasi `"SEND"`.
- [x] **Batch 5B — Dispatch Tests & UI:** 10 integration test API dispatch, dialog konfirmasi `"SEND"` di UI, indikator status `DISPATCHED`, dan build Next.js tervalidasi.
- [x] **Staging Smoke Adaptation:** Script `telegram_broadcast_staging_smoke.py` diselaraskan dengan dispatch gate baru.

---

### 🟡 Fase 4: Persiapan Upgrade VPS & Rollout Web (In Progress)
- [x] Menjaga `payment-bot` tetap stabil dan aktif di VPS 1GB Domainesia.
- [ ] **Upgrade VPS Domainesia ke 4GB RAM** (mencegah OOM killer saat menjalankan API + Web + PostgreSQL bersamaan).
- [ ] Verifikasi dan perbarui Production Telegram Bot Token di konfigurasi server (`shared/web.env`).
- [ ] Setup Nginx Reverse Proxy dan SSL Let's Encrypt untuk domain `viralinmas.biz.id`.
- [ ] Validasi migrasi database Alembic ke PostgreSQL staging/production (`8e2f91c6b4a0_add_expiry_notifications`).
- [ ] Jalankan dan aktifkan service `viralinmas-api` dan `viralinmas-web` di PM2 VPS.
- [ ] End-to-end smoke test pada production dashboard.

---

### ⚪ Fase 5: Pengembangan Lanjutan / Next Milestones (Backlog)
- [ ] **Web 2.0 — Advanced Revenue Analytics:** Visualisasi grafik omzet harian/bulanan, tren paket VIP terlaris, dan retensi pelanggan.
- [x] **Auto Expiry Notification:** Durasi paket dikelola dari web dan bot mengirim pengingat perpanjangan H-3/H-1 secara idempotent sebelum hak akses kedaluwarsa.
- [ ] **Multi-Bot Gateway:** Kemampuan mengelola lebih dari satu bot Telegram dalam satu control plane.
- [ ] **Export & Automated Backup Report:** Backup otomatis harian database dan ekspor laporan transaksi ke CSV/Excel.

---

## 🔒 Aturan Keselamatan & Safety Rules

1. **DEV vs Production Database:** Environment DEV **dilarang keras** menghubungkan langsung ke production database atau `bot.db` production.
2. **Kerahasiaan Kredensial:** Jangan pernah mencantumkan atau meng-commit token Telegram, password database, session secret, atau file `.env` ke Git.
3. **Dual Gate Broadcast:** Worker broadcast tidak boleh otomatis mengirim pesan planned tanpa dispatch eksplisit oleh OWNER.
4. **Alur Perubahan Git:**
   * Gunakan `git add` path-spesifik (hindari `git add .`).
   * Jangan gunakan perintah reset/clean yang destruktif.
   * Setiap batch perubahan wajib lolos cumulative test gate sebelum digabung ke `main`.

Panduan preflight, environment, Nginx/TLS, backup, migrasi, dan restart PM2 tersedia di [`deploy/README.md`](deploy/README.md).

---

## 💻 Panduan Menjalankan di Lokal (Development)

### Prasyarat
* Python 3.12 (`backend\.venv`)
* Node.js 20+ / npm
* Docker Desktop (untuk PostgreSQL DEV)
* Windows PowerShell

### Konvensi Terminal
* `BE-RUN` : Server FastAPI (`uvicorn app.main:app --reload --port 8000`)
* `BE-DEV` : Testing & Migrasi (`pytest`, `alembic`)
* `FE-RUN` : Next.js Dev (`npm run dev`)
* `FE-DEV` : Build & Lint (`npm.cmd run build`)
* `PAYMENT-RUN` : Payment Bot Telegram
* `PAYMENT-DEV` : Development Bot

### Menjalankan Backend & Frontend

1. **Jalankan Database DEV:**
   ```powershell
   docker compose up -d postgres
   ```

2. **Jalankan Backend (Terminal BE-RUN):**
   ```powershell
   cd C:\VIRALINMAS-DEV\viralinmas-web\backend
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
   ```

3. **Jalankan Frontend (Terminal FE-RUN):**
   ```powershell
   cd C:\VIRALINMAS-DEV\viralinmas-web\frontend
   npm run dev
   ```

4. **Menjalankan Pengujian (Terminal BE-DEV):**
   ```powershell
   cd C:\VIRALINMAS-DEV\viralinmas-web
   & .\backend\.venv\Scripts\python.exe -m pytest .\backend\tests -q
   ```

---

## 🌐 Endpoint Lokal
* **Web Dashboard:** http://localhost:3000
* **API Documentation (DEV):** http://localhost:8000/docs
* **API Health Check:** http://localhost:8000/api/v1/health
