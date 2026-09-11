# VIRALINMAS — Setup Laptop/PC Baru Sampai Siap Coding

**Versi:** 1.1
**Tanggal:** 2026-09-11
**Tujuan:** panduan dari PC Windows baru/warnet sampai project VIRALINMAS siap dijalankan dan dikembangkan secara lokal.

> Dokumen ini dibuat untuk workflow VIRALINMAS saat ini:
>
> - `viralinmas-web` = project aktif / control plane platform.
> - `payment-bot` = project aktif dan canonical Payment Bot.
> - Repository Payment legacy disimpan di `_archive/`, bukan dimasukkan ke active workspace.
> - Master PRD = `viralinmas-web/docs/prd/VIRALINMAS_MASTER_PRD.md`.
> - Master Checklist = `viralinmas-web/docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`.
> - Coding dilakukan **per batch**, diuji lokal, baru commit.
> - Jangan gunakan database production, bot token production, atau `.env` production saat development di PC publik/warnet.

---

# 0. Yang Harus Disiapkan Sebelum Pergi ke Warnet

Simpan di Google Drive/USB:

```text
VIRALINMAS/
├── viralinmas-web/
└── payment-bot/
```

Sangat disarankan membawa **copy folder project lengkap yang masih memiliki folder `.git` masing-masing** agar history commit lokal tetap ikut.

Pastikan struktur:

```text
C:\dev-vir\
├── viralinmas-web\.git\
└── payment-bot\.git\
```

**Jangan membuat `.git` di `C:\dev-vir`** karena setiap project harus tetap menjadi repository terpisah.

Sebelum upload backup ke Drive/USB, jangan sertakan credential production seperti:

```text
.env production
.env.local yang berisi secret
Telegram bot token production
database password production
private key
session/cookie production
service account credential
backup database production
```

File `.env.example` boleh dibawa.

Jika ingin membawa `.env` development, pastikan seluruh isinya benar-benar dummy/development.

---

# 1. Cek Kondisi PC Warnet

Buka **Windows PowerShell**.

Cek Windows Package Manager:

```powershell
winget --version
```

Jika command tersedia, instalasi dapat dilakukan hampir seluruhnya dari PowerShell.

Jika `winget` tidak ditemukan:

1. cek Microsoft Store / App Installer;
2. atau gunakan installer manual;
3. jika warnet memblokir instalasi/admin, minta izin operator.

> **Peringatan utama warnet:** Docker Desktop membutuhkan akses administrator, virtualization/WSL2, dan kadang restart. Ini bagian yang paling mungkin diblokir PC warnet.

---

# 2. Aplikasi yang Perlu Diinstall

## 2.1 Wajib

- Git
- Visual Studio Code
- Python 3.12
- Node.js LTS
- Docker Desktop **atau** PostgreSQL 16 lokal
- 7-Zip

## 2.2 VS Code Extension

- Python
- Pylance
- ESLint
- Google Antigravity
- Cline

## 2.3 Opsional

- Prettier
- GitLens
- browser Chrome/Edge untuk local smoke test

---

# 3. Install Aplikasi lewat PowerShell

Sebaiknya buka PowerShell **Run as Administrator** untuk tahap instalasi.

## 3.1 Git

```powershell
winget install -e --id Git.Git --accept-package-agreements --accept-source-agreements
```

## 3.2 Visual Studio Code

```powershell
winget install -e --id Microsoft.VisualStudioCode --accept-package-agreements --accept-source-agreements
```

## 3.3 Python 3.12

Project backend saat ini menggunakan Python 3.12.

```powershell
winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
```

## 3.4 Node.js LTS

```powershell
winget install -e --id OpenJS.NodeJS.LTS --accept-package-agreements --accept-source-agreements
```

## 3.5 7-Zip

```powershell
winget install -e --id 7zip.7zip --accept-package-agreements --accept-source-agreements
```

## 3.6 Docker Desktop — pilihan utama

```powershell
winget install -e --id Docker.DockerDesktop --accept-package-agreements --accept-source-agreements
```

Setelah instalasi Docker Desktop:

1. restart Windows jika diminta;
2. buka Docker Desktop;
3. tunggu sampai Docker Engine aktif;
4. jika diminta, aktifkan WSL2;
5. jangan lanjut sebelum Docker benar-benar berjalan.

### Jika Docker tidak bisa dipasang di warnet

Jangan mengubah aplikasi ke SQLite hanya untuk mengakali environment.

Alternatif yang benar adalah **PostgreSQL 16 native**.

Cari package yang tersedia:

```powershell
winget search PostgreSQL
```

Pilih PostgreSQL 16 dari hasil resmi yang tersedia pada PC tersebut.

Jika instalasi PostgreSQL juga diblokir, development backend yang membutuhkan database tidak dapat diuji penuh pada PC tersebut. Coding masih bisa dilakukan, tetapi database integration/local smoke harus ditunda ke environment yang memiliki PostgreSQL.

---

# 4. Restart Terminal dan Verifikasi Instalasi

Tutup PowerShell/VS Code lama lalu buka kembali.

Jalankan:

```powershell
git --version
code --version
python --version
py -3.12 --version
node --version
npm --version
docker --version
docker compose version
```

Contoh yang penting:

```text
Python 3.12.x
Node.js LTS
Docker + Docker Compose tersedia
```

Jika `docker` belum dikenali setelah install, restart Windows atau buka terminal baru.

---

# 5. Install Extension VS Code lewat Terminal

## Python

```powershell
code --install-extension ms-python.python
```

## Pylance

```powershell
code --install-extension ms-python.vscode-pylance
```

## ESLint

```powershell
code --install-extension dbaeumer.vscode-eslint
```

## Prettier — opsional

```powershell
code --install-extension esbenp.prettier-vscode
```

## Google Antigravity

```powershell
code --install-extension Google.google-antigravity
```

Setelah install, buka Antigravity di VS Code dan login dengan akun yang digunakan.

## Cline

```powershell
code --install-extension saoudrizwan.claude-dev
```

Setelah install, buka Cline dan login/configure provider sesuai akun yang digunakan.

> Jangan berikan auto-approval penuh untuk command destructive. Review diff dan terminal command yang akan dijalankan agent.

---

# 6. Copy Project ke PC

Buat folder kerja:

```powershell
New-Item -ItemType Directory -Force C:\dev-vir
```

Extract/copy project menjadi:

```text
C:\dev-vir\
├── viralinmas-web\
└── payment-bot\
```

Cek:

```powershell
Get-ChildItem C:\dev-vir
```

Cek `.git` masing-masing:

```powershell
Get-ChildItem C:\dev-vir\viralinmas-web -Force
Get-ChildItem C:\dev-vir\payment-bot -Force
```

Pastikan `.git` berada **di dalam masing-masing project**.

Jangan jalankan:

```powershell
git init
```

dari:

```text
C:\dev-vir
```

---

# 7. Buat VS Code Workspace untuk Project Aktif

Ini lebih aman daripada menjadikan folder induk sebagai Git repository.

Jalankan:

```powershell
@'
{
  "folders": [
    { "path": "viralinmas-web" },
    { "path": "payment-bot" }
  ],
  "settings": {}
}
'@ | Set-Content -Encoding UTF8 C:\dev-vir\VIRALINMAS.code-workspace
```

Buka:

```powershell
code C:\dev-vir\VIRALINMAS.code-workspace
```

Dengan cara ini Antigravity/Cline dapat membaca project aktif dalam satu workspace, tetapi Git masing-masing tetap terpisah.

---

# 8. Audit Git Sebelum Coding

## viralinmas-web

```powershell
cd C:\dev-vir\viralinmas-web
git status
git log -5 --oneline
```

## payment-bot

```powershell
cd C:\dev-vir\payment-bot
git status
git log -5 --oneline
```

Target sebelum memulai batch baru:

```text
working tree clean
```

Jika ada perubahan yang belum diketahui asalnya, **jangan langsung `git add .`**. Audit dulu.

---

# 9. Pastikan Dokumentasi Source of Truth Ada

Cek:

```powershell
Test-Path C:\dev-vir\viralinmas-web\docs\prd\VIRALINMAS_MASTER_PRD.md
Test-Path C:\dev-vir\viralinmas-web\docs\prd\VIRALINMAS_MASTER_CHECKLIST.md
Test-Path C:\dev-vir\viralinmas-web\docs\project\CURRENT_TASK.md
Test-Path C:\dev-vir\viralinmas-web\docs\project\DECISIONS.md
Test-Path C:\dev-vir\viralinmas-web\docs\project\MIGRATION_PARITY.md
```

Semua yang wajib harus menghasilkan:

```text
True
```

Urutan source of truth:

1. keputusan terbaru owner;
2. `docs/prd/VIRALINMAS_MASTER_PRD.md`;
3. `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`;
4. `docs/project/CURRENT_TASK.md`;
5. `docs/project/DECISIONS.md`;
6. `docs/project/MIGRATION_PARITY.md`;
7. technical docs;
8. source code + automated test sebagai fakta implementasi;
9. `docs/archive/` hanya historical reference.

---

# 10. Setup Environment Development

Masuk ke web:

```powershell
cd C:\dev-vir\viralinmas-web
```

## 10.1 Root Docker/PostgreSQL env

Jika `.env` belum ada:

```powershell
Copy-Item .env.example .env
```

Buka:

```powershell
code .env
```

Gunakan **development value**, misalnya:

```env
POSTGRES_DB=viralinmas_dev
POSTGRES_USER=viralinmas
POSTGRES_PASSWORD=change_me
POSTGRES_PORT=5432

DEV_OWNER_USERNAME=dev-owner
DEV_OWNER_PASSWORD=ganti-password-dev-minimal-12-karakter
```

## 10.2 Backend env

```powershell
Copy-Item backend\.env.example backend\.env
code backend\.env
```

Pastikan minimal:

```env
APP_ENV=development
DATABASE_URL=postgresql+psycopg://viralinmas:change_me@localhost:5432/viralinmas_dev
FRONTEND_ORIGIN=http://localhost:3000

DEV_OWNER_USERNAME=dev-owner
DEV_OWNER_PASSWORD=ganti-password-dev-minimal-12-karakter

TELEGRAM_MEMBERSHIP_EXECUTION_ENABLED=false
TELEGRAM_TRANSACTION_EXECUTION_ENABLED=false
TELEGRAM_BROADCAST_EXECUTION_ENABLED=false
```

**Semua Telegram execution flag harus FALSE untuk smoke test awal.**

Jangan gunakan token/customer production.

## 10.3 Frontend env

Jika `.env.local` belum ada:

```powershell
Copy-Item frontend\.env.local.example frontend\.env.local
```

Isinya:

```env
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1
```

---

# 11. Jalankan PostgreSQL Development

Jika menggunakan Docker Desktop:

```powershell
cd C:\dev-vir\viralinmas-web
docker compose up -d postgres
```

Cek:

```powershell
docker compose ps
```

Harus terlihat PostgreSQL healthy/running.

Lihat log jika bermasalah:

```powershell
docker compose logs postgres
```

> Gunakan `docker compose down` untuk stop tanpa menghapus data.
>
> `docker compose down -v` akan menghapus volume/database development. Jangan pakai `-v` kecuali memang ingin reset total.

---

# 12. Setup Backend FastAPI

Buka terminal VS Code baru:

```powershell
cd C:\dev-vir\viralinmas-web\backend
```

Buat virtual environment:

```powershell
py -3.12 -m venv .venv
```

Jika PowerShell menolak activation:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
```

Aktifkan:

```powershell
.\.venv\Scripts\Activate.ps1
```

Upgrade pip:

```powershell
python -m pip install --upgrade pip
```

Install dependency:

```powershell
pip install -r requirements.txt
```

Database migration:

```powershell
python -m alembic upgrade head
```

Seed owner development:

```powershell
python scripts\seed_dev_owner.py
```

Jalankan test:

```powershell
python -m pytest -q
```

Cek Alembic:

```powershell
python -m alembic check
```

Jalankan backend:

```powershell
python -m uvicorn app.main:app --reload --port 8000
```

Backend:

```text
http://localhost:8000
```

Swagger development:

```text
http://localhost:8000/docs
```

---

# 13. Setup Frontend Next.js

Buka terminal baru:

```powershell
cd C:\dev-vir\viralinmas-web\frontend
```

Karena repository memiliki `package-lock.json`, gunakan:

```powershell
npm ci
```

Cek lint:

```powershell
npm run lint
```

Opsional cek production build:

```powershell
npm run build
```

Jalankan development server:

```powershell
npm run dev
```

Buka:

```text
http://localhost:3000
```

---

# 14. Smoke Test Awal

Sebelum coding batch baru, cek:

```text
[ ] PostgreSQL running
[ ] Alembic upgrade head berhasil
[ ] backend health berjalan
[ ] Swagger dapat dibuka
[ ] frontend dapat dibuka
[ ] login dev owner berhasil
[ ] dashboard dapat dibuka
[ ] Transactions dapat dibuka
[ ] Transaction Detail dapat dibuka
[ ] Settings dapat dibuka
[ ] Talent dapat dibuka
[ ] Telegram Actions dapat dibuka
[ ] tidak ada Telegram side effect live
```

Jika ada yang gagal, jangan mulai batch baru sebelum baseline environment dipahami.

---

# 15. Kondisi Project Saat Panduan Ini Dibuat

Patokan status harus tetap di Master Checklist, bukan di dokumen setup ini.

Konteks terakhir:

```text
Batch 00-DOCS
→ dokumentasi/PRD sedang difinalisasi sebagai baseline resmi.

Batch 01 — Transaction Decision Queue
→ LOCAL PASS.

Batch 02 — Transaction Worker / Finalizer
→ implemented/automated tested, tetapi perlu local verification sebelum dinyatakan LOCAL PASS.

Kandidat berikutnya setelah audit:
→ Transaction Recovery & Staging Harness.
```

**Selalu baca checklist terbaru karena status di atas dapat berubah.**

---

# 16. Workflow Coding Per Batch

Setiap batch wajib:

```text
Baca PRD + Checklist
        ↓
Audit status aktual
        ↓
Tentukan SATU batch
        ↓
Antigravity audit / plan
        ↓
Review plan
        ↓
Cline implement
        ↓
Automated test
        ↓
git diff --check
        ↓
Owner local smoke test
        ↓
Update Checklist / Current Task / docs terkait
        ↓
git commit
        ↓
Batch berikutnya
```

Jangan mengerjakan dua batch besar sekaligus.

---

# 17. Pembagian Tugas AI

## ChatGPT

Peran:

- Product Architect
- penjaga Master PRD
- roadmap/scope
- batch planning
- final audit/reviewer
- menjaga agar implementasi tetap sesuai tujuan produk

## Antigravity

Peran:

- repository-wide audit
- dependency analysis
- technical plan
- menemukan gap/race/security/test issue

Default: **PLAN/AUDIT dahulu, jangan langsung edit**.

## Cline

Peran:

- implementer satu batch
- edit source
- menjalankan test/lint/build
- self-review diff
- menyiapkan local smoke test

Default: jangan commit sampai owner menyatakan local smoke test lolos.

---

# 18. PROMPT AWAL — ChatGPT

Gunakan saat memulai chat/sesi baru.

Jika ChatGPT tidak memiliki akses ke folder lokal, upload minimal:

```text
VIRALINMAS_MASTER_PRD.md
VIRALINMAS_MASTER_CHECKLIST.md
CURRENT_TASK.md
DECISIONS.md
MIGRATION_PARITY.md
```

Prompt:

```text
Saya melanjutkan development VIRALINMAS.

Anda bertindak sebagai Product Architect, Technical Project Manager, dan Final Reviewer.

LOKASI PROJECT LOKAL:
C:\dev-vir\
├── viralinmas-web
└── payment-bot

SOURCE OF TRUTH:
1. keputusan terbaru saya sebagai owner;
2. viralinmas-web/docs/prd/VIRALINMAS_MASTER_PRD.md;
3. viralinmas-web/docs/prd/VIRALINMAS_MASTER_CHECKLIST.md;
4. viralinmas-web/docs/project/CURRENT_TASK.md;
5. viralinmas-web/docs/project/DECISIONS.md;
6. viralinmas-web/docs/project/MIGRATION_PARITY.md;
7. source code + automated test sebagai fakta implementasi aktual.

STATUS PROJECT:
- viralinmas-web = project aktif / platform control plane.
- payment-bot = project aktif dan canonical Payment Bot.
- snapshot legacy berada di `_archive/` dan hanya digunakan untuk audit/read-only bila diperlukan.
- Master PRD dan Master Checklist menggunakan Bahasa Indonesia.
- coding dilakukan per batch.
- tidak menggunakan GitHub sebagai workflow utama saat ini; Git hanya lokal.
- jangan menyentuh production DB/credential/token.
- jangan mengubah .env production.
- jangan memperluas scope di luar Master PRD tanpa approval saya.

ATURAN STATUS:
Jangan menandai fitur DONE hanya karena sudah coded.
Bedakan:
- coded
- automated tested
- local smoke passed
- staging passed
- production verified

WORKFLOW:
1. baca PRD/checklist/current task terlebih dahulu;
2. audit status aktual;
3. tentukan satu batch berikutnya berdasarkan dependency;
4. jelaskan tujuan, risiko, file/domain terdampak, dan acceptance criteria;
5. setelah implementasi, audit hasil;
6. update Master Checklist setiap batch;
7. update Current Task;
8. update Master PRD hanya bila ada perubahan arah/scope/architecture produk;
9. git diff --check;
10. local smoke test;
11. baru commit;
12. jangan lanjut batch berikutnya sebelum saya menyatakan batch lolos.

Jika konteks checklist berbeda dengan asumsi lama, ikuti checklist/keputusan terbaru.

Mulai dengan membaca status terbaru dan jelaskan:
A. posisi project saat ini;
B. blocker yang ada;
C. satu batch yang paling tepat dikerjakan berikutnya.
```

---

# 19. PROMPT AWAL — Antigravity

Paste ke Antigravity setelah membuka workspace `VIRALINMAS.code-workspace`.

```text
Anda bertindak sebagai Senior Software Architect dan Repository Auditor untuk VIRALINMAS.

Workspace:
1. viralinmas-web = project aktif / platform control plane.
2. payment-bot = project aktif dan canonical Payment Bot.

WAJIB BACA:
viralinmas-web/docs/prd/VIRALINMAS_MASTER_PRD.md
viralinmas-web/docs/prd/VIRALINMAS_MASTER_CHECKLIST.md
viralinmas-web/docs/project/CURRENT_TASK.md
viralinmas-web/docs/project/DECISIONS.md
viralinmas-web/docs/project/MIGRATION_PARITY.md

Baca technical docs terkait bila relevan:
viralinmas-web/docs/architecture/ARCHITECTURE.md
viralinmas-web/docs/architecture/DATABASE.md
viralinmas-web/docs/architecture/SECURITY.md
viralinmas-web/docs/architecture/DEPLOYMENT.md

TUGAS AWAL ANDA HANYA AUDIT DAN PLAN.

JANGAN:
- edit file;
- commit;
- push;
- mengubah .env;
- menggunakan credential production;
- melakukan database write production;
- menjalankan Telegram live;
- memperluas scope di luar Master PRD.

Audit:
1. status implementasi aktual vs Master Checklist;
2. gap source code vs Master PRD;
3. Payment Bot parity terhadap payment-bot final;
4. database/schema mismatch;
5. unsafe Telegram side effect;
6. idempotency/race condition;
7. auth/RBAC/security issue;
8. stale docs;
9. dead/duplicate logic;
10. test gap.

Prioritaskan:
P0 = blocker/safety
P1 = penting
P2 = improvement

Pertahankan architecture:
Web/API -> DB/outbox -> worker -> Telegram API.

Jangan membuat website memanggil Telegram handler secara langsung.

OUTPUT:
A. status aktual;
B. temuan audit;
C. gap terhadap PRD;
D. risiko;
E. satu batch berikutnya yang direkomendasikan;
F. file/domain yang diperkirakan terdampak;
G. test yang dibutuhkan;
H. acceptance criteria;
I. hal yang tidak boleh diubah dalam batch.

STOP setelah plan.
Tunggu approval owner sebelum edit code.
```

---

# 20. PROMPT AWAL — Cline

Gunakan setelah batch dan plan sudah disetujui.

```text
Anda adalah Senior Implementation Engineer untuk VIRALINMAS.

Kerjakan HANYA satu batch yang diberikan.
Jangan memperluas scope.

SOURCE OF TRUTH:
viralinmas-web/docs/prd/VIRALINMAS_MASTER_PRD.md
viralinmas-web/docs/prd/VIRALINMAS_MASTER_CHECKLIST.md
viralinmas-web/docs/project/CURRENT_TASK.md
viralinmas-web/docs/project/DECISIONS.md
viralinmas-web/docs/project/MIGRATION_PARITY.md

PROJECT:
- viralinmas-web = active platform.
- payment-bot = active canonical Payment Bot.
- legacy Payment snapshots berada di `_archive/` dan hanya untuk audit/read-only.

SEBELUM EDIT:
1. baca dokumen source of truth;
2. baca source terkait;
3. jika Payment Bot feature, bandingkan payment-bot final;
4. jelaskan implementation plan singkat;
5. pastikan tidak conflict dengan Master PRD.

IMPLEMENTATION RULES:
- jangan mengubah business rule Payment Bot tanpa approval;
- jangan fuzzy-match identifier/package;
- Telegram side effect harus idempotent;
- web menggunakan action/outbox/worker;
- jangan simpan password/token/secret di source;
- jangan tampilkan nilai .env;
- jangan menyentuh production database;
- jangan git push;
- jangan refactor besar di luar scope;
- pertahankan backward compatibility yang masih diperlukan;
- write operation penting harus mempunyai audit trail jika architecture mendukung.

SETELAH CODING:
1. jalankan targeted test;
2. jalankan regression test domain terkait;
3. jalankan compile/type/lint/build yang tersedia;
4. jalankan git diff --check;
5. review sendiri git diff;
6. perbaiki regression;
7. update VIRALINMAS_MASTER_CHECKLIST.md;
8. update CURRENT_TASK.md;
9. update MIGRATION_PARITY.md bila Payment migration terkait;
10. update README/DECISIONS/ARCHITECTURE/DATABASE/SECURITY hanya jika memang terdampak;
11. jangan klaim Local Smoke/Staging/Production PASS jika belum benar-benar diuji;
12. JANGAN COMMIT DULU.

OUTPUT AKHIR:
- ringkasan perubahan;
- file berubah;
- migration/schema impact;
- test + hasil;
- risiko tersisa;
- langkah manual local smoke;
- proposed commit message.

STOP.
Tunggu owner melakukan local smoke test.
```

Setelah master prompt, tambahkan task batch spesifik, contoh:

```text
BATCH:
Batch XX — <nama batch>

Tujuan dan acceptance criteria mengikuti Master Checklist dan plan yang sudah disetujui.

Kerjakan sekarang.
```

---

# 21. Aturan Menggunakan Antigravity dan Cline Bersamaan

**Jangan jalankan Antigravity dan Cline dalam mode edit pada file/batch yang sama secara bersamaan.**

Pola:

```text
Antigravity
AUDIT/PLAN
   ↓
owner/ChatGPT review
   ↓
Cline
IMPLEMENT
   ↓
owner local smoke
```

Kalau Cline sudah mengedit project, jangan meminta Antigravity melakukan implementasi versi alternatif tanpa lebih dulu review Git diff.

---

# 22. Git Local Workflow Per Batch

Sebelum batch:

```powershell
cd C:\dev-vir\viralinmas-web
git status
```

Setelah coding:

```powershell
git diff --check
git diff --stat
git status
```

Setelah owner local smoke **LOLOS**:

```powershell
git add -A
git diff --cached --stat
git commit -m "feat: <ringkasan batch>"
```

Lalu:

```powershell
git status
git log -3 --oneline
```

Target:

```text
working tree clean
```

Untuk perubahan project aktif, commit dilakukan di repository masing-masing.

---

# 23. Checklist Cepat Setiap Kali Datang ke PC Baru

```text
[ ] Git installed
[ ] VS Code installed
[ ] Python 3.12 installed
[ ] Node.js LTS installed
[ ] Docker/PostgreSQL tersedia
[ ] Antigravity installed + login
[ ] Cline installed + login
[ ] seluruh project aktif sudah dicopy
[ ] tidak ada parent .git di C:\dev-vir
[ ] repository history tersedia
[ ] Master PRD tersedia
[ ] Master Checklist tersedia
[ ] .env DEVELOPMENT dibuat
[ ] Telegram execution flags FALSE
[ ] PostgreSQL running
[ ] Python venv dibuat
[ ] pip dependency installed
[ ] Alembic migration berhasil
[ ] dev owner seeded
[ ] backend test dijalankan
[ ] backend running
[ ] npm ci berhasil
[ ] frontend lint dijalankan
[ ] frontend running
[ ] login web berhasil
[ ] git status dipahami
[ ] baru mulai coding batch
```

---

# 24. Saat Selesai Kerja di Warnet

Karena ini komputer publik, lakukan cleanup.

## 24.1 Commit perubahan lokal terlebih dahulu

Hanya setelah batch lolos:

```powershell
git status
git add -A
git commit -m "<commit batch>"
```

## 24.2 Backup source

Simpan copy project terbaru ke Drive/USB.

Jangan upload:

```text
.env
backend\.env
frontend\.env.local
.venv
node_modules
credential/token
```

History `.git` boleh dibawa jika memang ingin mempertahankan local commit history.

## 24.3 Stop Docker

```powershell
cd C:\dev-vir\viralinmas-web
docker compose down
```

Jika database development harus benar-benar dihapus dari PC warnet:

```powershell
docker compose down -v
```

Gunakan `-v` hanya saat yakin data tersebut disposable development data.

## 24.4 Hapus credential lokal

Hapus:

```text
C:\dev-vir\viralinmas-web\.env
C:\dev-vir\viralinmas-web\backend\.env
C:\dev-vir\viralinmas-web\frontend\.env.local
```

## 24.5 Sign out

Logout dari:

- Antigravity/Google;
- Cline/provider;
- browser;
- Google Drive;
- akun lain yang digunakan.

Jangan pilih "remember me" pada PC warnet.

## 24.6 Hapus project dari PC warnet setelah backup

Setelah yakin backup berhasil:

```powershell
Remove-Item -Recurse -Force C:\dev-vir
```

Kosongkan Recycle Bin jika diperlukan.

---

# 25. Quick Start — Versi Singkat

Setelah semua aplikasi sudah terinstall:

```powershell
# buka workspace
code C:\dev-vir\VIRALINMAS.code-workspace

# postgres
cd C:\dev-vir\viralinmas-web
docker compose up -d postgres

# backend
cd C:\dev-vir\viralinmas-web\backend
.\.venv\Scripts\Activate.ps1
python -m alembic upgrade head
python -m uvicorn app.main:app --reload --port 8000

# TERMINAL BARU — frontend
cd C:\dev-vir\viralinmas-web\frontend
npm run dev
```

Buka:

```text
Web       : http://localhost:3000
API       : http://localhost:8000
API Docs  : http://localhost:8000/docs
```

---

# 26. Prinsip Keamanan yang Tidak Boleh Dilanggar

1. Jangan pernah memakai `.env` production di warnet.
2. Jangan pernah paste Telegram production token ke AI/chat.
3. Jangan sambungkan development ke database production.
4. Telegram execution flag default harus `false`.
5. Jangan melakukan destructive database command tanpa backup dan scope yang jelas.
6. Jangan memberi AI agent auto-approval terhadap command berisiko.
7. Jangan commit secret.
8. Jangan meninggalkan akun login atau project di PC publik setelah selesai.
9. Jangan menandai batch DONE sebelum local smoke benar-benar lolos.
10. Master Checklist harus diupdate setiap batch.

---

**Akhir dokumen.**
