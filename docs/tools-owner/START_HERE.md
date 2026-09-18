# VIRALINMAS — START HERE

Panduan praktis owner untuk PC baru / warnet / laptop teman / fresh install:
software, setup, jalankan project, test, dan pindah PC dengan aman.

Untuk aturan kerja AI, baca [AI_OPERATING_RULES.md](AI_OPERATING_RULES.md).
Untuk status task aktif, baca [`docs/CURRENT_TASK.md`](../CURRENT_TASK.md).

## 0. Aturan safety sebelum mulai

- Jangan copy/simpan `.env` production, database dump, SSH root credential,
  token, atau recovery material ke PC warnet.
- Satu repo aktif saja; clone hanya yang sedang dikerjakan.
- Jangan buat `.git` di `C:\dev-vir`.
- Sign out dan bersihkan credential sebelum meninggalkan PC publik (bagian 12).

## 1. Software yang dibutuhkan

Semua repo: Git, VS Code, browser.
Web: Python 3.12, Node.js (npm), PostgreSQL development.
Docker hanya bila task memang membutuhkan.

Install via winget (PowerShell admin):

```powershell
winget install --id Git.Git -e
winget install --id Microsoft.VisualStudioCode -e
winget install --id Python.Python.3.12 -e
winget install --id OpenJS.NodeJS.LTS -e
winget install --id PostgreSQL.PostgreSQL.16 -e
```

Jika `winget` tidak tersedia, unduh installer resmi dari situs masing-masing.

Verify:

```powershell
git --version; code --version; python --version; node --version; npm.cmd --version
psql --version
```

## 2. VS Code

- Sign in dengan GitHub owner, aktifkan **Settings Sync**.
- Profile: **VIRALINMAS DEV** (extensions inti: Python, Pylance, ESLint,
  Tailwind, Prettier, vs Code infra).
- Settings Sync **menyimpan**: profile, extensions, settings.
- Settings Sync **TIDAK menyimpan**: `.env`, token, password, API key, SSH key.
  Semua secret dikonfigurasi manual per PC.

## 3. Clone project

Empat project aktif (clone satu saja):

| Project | Path | Remote |
|---|---|---|
| Web | `C:\dev-vir\viralinmas-web` | `https://github.com/faiqulhikam07/viralinmas-web.git` |
| Payment | `C:\dev-vir\payment-bot` | `https://github.com/faiqulhikam07/payment-bot.git` |
| Media | `C:\dev-vir\media-bot` | `https://github.com/faiqulhikam07/media-bot.git` |
| Menfess | `C:\dev-vir\menfess` | `https://github.com/faiqulhikam07/menfess-bot.git` |

```powershell
mkdir C:\dev-vir -Force
cd C:\dev-vir
git clone https://github.com/faiqulhikam07/viralinmas-web.git
cd viralinmas-web
code .
```

## 4. Setup Web (shortcut terverifikasi)

Shortcut lengkap (Python venv + npm deps):

```powershell
Set-Location C:\dev-vir\viralinmas-web
.\scripts\setup-dev.ps1
```

Manual bila diperlukan:

```powershell
# Backend
cd C:\dev-vir\viralinmas-web\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Frontend
cd C:\dev-vir\viralinmas-web\frontend
npm.cmd install
```

## 5. PostgreSQL dev

- PostgreSQL service berjalan, port default `5432`.
- Buat database dev: `viralinmas_dev`.
- Konfigurasi koneksi via `backend/.env` — isi variable dari
  `backend/.env.example`; **jangan pernah commit file `.env` asli**.
- Nilai variable tidak didokumentasikan di repo (owner isi manual).

```powershell
# contoh membuat database (psql sebagai superuser lokal)
psql -U postgres -c "CREATE DATABASE viralinmas_dev;"
```

## 6. Migration + seed dev owner

```powershell
cd C:\dev-vir\viralinmas-web\backend
# load .env ke session dulu (baca .env.example / script owner), lalu:
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m scripts.seed_dev_owner
```

## 7. Run Backend + Frontend

Terminal 1 — backend:

```powershell
cd C:\dev-vir\viralinmas-web\backend
# pastikan env .env sudah di-load ke session (DATABASE_URL, APP_ENV, dst.)
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Terminal 2 — frontend:

```powershell
cd C:\dev-vir\viralinmas-web\frontend
npm.cmd run dev
```

URL lokal: frontend `http://localhost:3000`, API `http://127.0.0.1:8000`.
Test login DEV memakai owner hasil `seed_dev_owner`. Jika login gagal, cek:
PostgreSQL jalan, `5432` reachable, `viralinmas_dev` ada, alembic sukses, seed
sukses, backend di-restart setelah env berubah.

## 8. Test

Backend:

```powershell
cd C:\dev-vir\viralinmas-web\backend
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m alembic check
```

Frontend:

```powershell
cd C:\dev-vir\viralinmas-web\frontend
npm.cmd run lint
npm.cmd run build
```

Deployment script validation (bila berubah): `bash -n deploy/scripts/*.sh`.

Jangan menjalankan Telegram live, production DB, atau migration production
sebagai test biasa. Suite tergated tertentu butuh environment variable khusus
(lihat nama file test terkait); biarkan ter-skip bila stack-nya tidak disiapkan.

## 9. Git read-only + rules

```powershell
cd C:\dev-vir\viralinmas-web
git status --short
git branch --show-current
git log --oneline -7
git remote -v
```

Sebelum checkpoint: `git diff --check`, `git status --short`, `git diff --stat`.
Stage path-spesifik (`git add path\file`), jangan `git add .`. Commit/push/
merge hanya oleh owner.

## 10. 9Router — model gateway (VERIFIED)

9Router adalah model gateway, **bukan agent dan bukan source of truth**.
Detail koneksi/file pribadi (IP VPS, fingerprint, password, API key, private
key) **tidak** ada di dokumen ini — tersimpan di catatan infrastruktur privat
owner (Drive).

- Runtime di VPS di bawah PM2, versi terverifikasi: **0.5.81**.
- Mendengarkan **hanya** di VPS localhost `127.0.0.1:20128`; port ini **jangan
  pernah diekspos publik** (jangan buka UFW `20128`, jangan aktifkan public/
  Cloudflare tunnel bawaan — saat ini sengaja **OFF**).
- Setelah SSH tunnel yang disetujui aktif, buka dari PC lokal:
  - dashboard: `http://127.0.0.1:20128/dashboard`
  - API: `http://127.0.0.1:20128/v1`
- Keamanan dashboard sudah: password default diganti, login wajib, API key
  wajib. Jangan pernah menulis password/API key asli ke repo/chat.

### PC Windows tepercaya (pribadi)

- Akun khusus terbatas: `9router-tunnel`.
- Akses hanya SSH public-key + local TCP forwarding ke `127.0.0.1:20128`;
  tanpa shell interaktif/sudo/proyek/database.
- Auto-tunnel latar berjalan otomatis saat login, jadi owner biasanya **tidak
  perlu** terminal PowerShell yang terlihat.
- Jangan pernah mendokumentasikan path/nilai private key atau host/IP VPS.

### PC warnet/publik

- Akun khusus: `9router-warnet`. PasswordAuthentication **mati**,
  PubkeyAuthentication **nyala**; tanpa shell/sudo, hanya boleh local-forward
  ke `127.0.0.1:20128`.
- **Jangan** pakai credential SSH root, dan **jangan** copy private key
  laptop tepercaya ke PC publik.
- Alur per sesi:
  1. Buat key ED25519 sementara yang **baru** di PC publik itu.
  2. Otorisasi **hanya PUBLIC key-nya** sementara (server-side).
  3. Pakai key itu untuk SSH local tunnel.
  4. Buka dashboard lokal.
  5. Setelah sesi: revoke public key server-side.
  6. Verifikasi key sementara itu **sudah tidak bisa** login lagi.
  7. Hapus direktori key sementara dari PC publik + sign out/bersihkan
     credential browser (lihat bagian 12).
- Verifikasi fingerprint/IP VPS terhadap catatan infrastruktur privat owner
  (tidak ditulis di sini).

## 11. Pindah PC — apa yang tidak disimpan GitHub

GitHub menyimpan source. Berikut **tidak** ikut dan harus disiapkan manual
per PC (atau dipindah via channel aman pilihan owner):

- semua file `.env` lokal;
- credential: token, password, API key, SSH key, Telegram session;
- 9Router/provider credential;
- database lokal (migrasi ulang dari nol via Alembic);
- VS Code profile via Settings Sync account (bukan file).

## 12. Sebelum pulang dari warnet

```powershell
cd C:\dev-vir\viralinmas-web
git status --short        # pastikan WIP penting sudah commit/push
git log --oneline -5
```

Lalu:

1. Sign out GitHub, VS Code, ChatGPT, browser profile.
2. Hapus `.env` lokal, folder project (setelah source aman di remote),
   tunnel config, dan temporary export yang dibuat di PC itu.
3. Jika sempat memakai 9Router di PC ini: revoke public key sementara
   `9router-warnet` server-side, verifikasi key itu sudah tidak bisa login,
   lalu hapus direktori key sementaranya dari PC ini.
4. Hapus stored credentials dari credential manager/browser.
5. Jangan tinggalkan SSH key, root credential, token, dump, atau recovery code.
6. Revoke/rotate credential yang benar-benar terekspos.

## 13. Checklist cepat

```text
[ ] Git, VS Code, Python/Node/PostgreSQL tersedia (sesuai repo)
[ ] Satu repo dipilih dan diclone
[ ] AGENTS.md + docs/CURRENT_TASK.md dibaca
[ ] git status/branch/HEAD/remote dicek (read-only)
[ ] Dependency + .env lokal siap (tanpa production secret)
[ ] Alembic head + seed + run BE/FE + login DEV lolos (Web)
[ ] Targeted test sesuai task dijalankan
[ ] Diff/status direview; owner Git checkpoint setelah PASS
[ ] Logout + cleanup publik selesai sebelum pulang
[ ] (Opsional, bila pakai 9Router di PC publik) key sementara
    9router-warnet sudah direvoke + file key dihapus
```
