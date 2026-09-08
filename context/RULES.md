# Development Rules & Safety Guidelines — VIRALINMAS

## 1. Aturan Workflow Developer

User adalah solo developer. Seluruh interaksi dan instruksi asisten AI wajib mematuhi standar berikut:
1. **Bahasa Indonesia:** Gunakan Bahasa Indonesia yang lugas, profesional, dan mudah dipahami.
2. **Instruksi Praktis & Langsung:** Berikan langkah singkat dan jelas tanpa penjelasan teori yang bertele-tele.
3. **Perintah Siap Jalan (Copy-Paste Ready):** Sediakan command terminal lengkap yang siap dijalankan langsung di PowerShell.
4. **Sebutkan Terminal & Folder:** Selalu cantumkan nama terminal (misal: `BE-DEV`, `FE-DEV`) dan direktori kerja sebelum memberikan perintah.
5. **Batching Fitur:** Satukan perubahan yang berkaitan erat dalam 1 batch kerja, lalu validasi dengan 1 kali *cumulative test gate*.
6. **Perbaikan Error Terfokus:** Jika terjadi error atau kegagalan test, perbaiki hanya kode yang menyebabkan error tersebut tanpa mengutak-atik kode lain atau mengirimkan patch besar yang tidak perlu.

---

## 2. Konvensi Terminal

Gunakan penamaan terminal berikut untuk memisahkan proses:

| Terminal | Lingkungan / Fungsi | Contoh Perintah Utama |
| :--- | :--- | :--- |
| **`BE-RUN`** | Server FastAPI Persistent | `cd backend; .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000` |
| **`BE-DEV`** | Backend Testing & Migrasi | `& .\backend\.venv\Scripts\python.exe -m pytest .\backend\tests -q` |
| **`FE-RUN`** | Next.js Development Server | `cd frontend; npm run dev` |
| **`FE-DEV`** | Frontend Build & Lint | `cd frontend; npm.cmd run build` |
| **`PAYMENT-RUN`** | Bot Telegram Runtime | `cd bot-payment; python main.py` |
| **`PAYMENT-DEV`** | Script Development / Recovery | `cd bot-payment; python scripts/...` |

---

## 3. Aturan Keselamatan Kritis (Safety Rules)

### 🔴 Aturan 1: Isolasi Database Development vs Production
* Lingkungan DEV **dilarang keras** membaca atau menulis ke database PostgreSQL production atau `bot.db` production.
* Gunakan selalu container Docker PostgreSQL DEV lokal (`localhost:5432/viralinmas_dev`) untuk development dan testing.

### 🔴 Aturan 2: Kerahasiaan Kredensial & Secrets
* Dilarang meng-commit file `.env`, session token, password database, atau API token ke Git.
* Dilarang menampilkan token Telegram atau secret runtime di log atau pesan chat publik.
* File sensitif di server production disimpan eksklusif pada folder restricted `/root/viralinmas/shared/`.

### 🔴 Aturan 3: Dual Gate Pengiriman Broadcast Telegram
* **Development / Test:** Live send ke Telegram API wajib diblokir total (`telegram_broadcast_execution_enabled = False`).
* **Staging:** Wajib menggunakan filter whitelist `TELEGRAM_BROADCAST_STAGING_USER_IDS`. Pengiriman ke sembarang user ID diblokir.
* **Production:** Hanya aktif jika execution toggle diaktifkan secara eksplisit.
* Worker dilarang otomatis mengirim job berstatus `planned` tanpa dispatch gate.

### 🔴 Aturan 4: Retry Safety & Pencegahan Pesan Duplikat
* Hanya error HTTP 429 (Rate Limit) yang boleh di-retry secara otomatis.
* Error koneksi / timeout / 5xx **tidak boleh** di-retry otomatis, karena pesan mungkin sudah terkirim ke Telegram. Status recipient wajib ditandai `FAILED` dengan kode `UNCERTAIN_DELIVERY`.

### 🔴 Aturan 5: Broadcast Dispatch Gate
* Seluruh job broadcast baru berstatus `PLANNED` (hanya snapshot template dan recipient).
* Job baru boleh diambil worker jika `execution_requested_at` sudah terisi melalui endpoint:
  `POST /api/v1/payment/broadcast/jobs/{job_id}/dispatch` dengan konfirmasi `"SEND"`.

---

## 4. Standar Git & Version Control

1. **Path-Spesifik Git Add:**
   * Gunakan selalu `git add <path/spesifik>` (contoh: `git add backend/app/...`).
   * **Hindari `git add .`** untuk mencegah file temporary, cache, atau `.env` ter-commit tidak sengaja.
2. **Larangan Perintah Destruktif:**
   * Jangan gunakan `git reset --hard` atau `git clean -fd` tanpa instruksi eksplisit dari user.
3. **Cumulative Test Gate:**
   * Sebelum merge ke `main`, pastikan seluruh test suite backend lulus (`pytest` 100% pass) dan frontend lulus build (`npm run build`).
4. **Deploy Guard:**
   * Jangan melakukan deploy ke production hanya karena branch sudah di-merge ke `main`. Deployment production wajib mengikuti prosedur rollout terencana.

---

## 5. Prosedur Eksekusi Database Migrations (Alembic)

* File `alembic.ini` berada di dalam folder `backend/`.
* Eksekusi Alembic **wajib** dijalankan dengan context folder backend:
  ```powershell
  Push-Location .\backend
  & .\.venv\Scripts\python.exe -m alembic upgrade head
  Pop-Location
  ```
* Dilarang menjalankan `python -m alembic` dari root repository tanpa konfigurasi path yang tepat.
