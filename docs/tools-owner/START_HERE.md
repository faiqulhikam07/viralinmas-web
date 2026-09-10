# START HERE — VIRALINMAS / PAYMENT-BOT

Dokumen ini adalah panduan utama saat bekerja dari **PC baru / warnet / komputer sementara**.

Target workflow:

```text
Buka Chrome
→ buka GitHub / Project VIRALINMAS
→ buka START_HERE.md
→ buka PowerShell
→ install tools
→ clone repo
→ setup backend/frontend
→ buka CURRENT_TASK.md
→ lanjut batch aktif
```

> Prinsip utama: jangan menyentuh production, jangan memakai secret production, jangan aktifkan Telegram live, dan jangan melakukan commit/push otomatis.

---

## 1. Software Wajib

Install lewat **Windows PowerShell** menggunakan `winget`.

```powershell
winget install --id Microsoft.VisualStudioCode -e --accept-package-agreements --accept-source-agreements
winget install --id Git.Git -e --accept-package-agreements --accept-source-agreements
winget install --id Python.Python.3.12 -e --accept-package-agreements --accept-source-agreements
winget install --id OpenJS.NodeJS.LTS -e --accept-package-agreements --accept-source-agreements
winget install --id 9NT1R1C2HH7J --source msstore -e --accept-package-agreements --accept-source-agreements
```

Jika ChatGPT Desktop gagal dipasang karena Microsoft Store diblokir, gunakan **ChatGPT dari Chrome**. Itu bukan blocker.

### Docker Desktop — hanya jika batch butuh PostgreSQL / Docker

```powershell
winget install --id Docker.DockerDesktop -e --accept-package-agreements --accept-source-agreements
```

Untuk batch non-Docker, Docker boleh dilewati.

---

## 2. Refresh PATH Setelah Install

```powershell
$MachinePath = [System.Environment]::GetEnvironmentVariable("Path", "Machine")
$UserPath = [System.Environment]::GetEnvironmentVariable("Path", "User")
$env:Path = "$MachinePath;$UserPath"
```

Kalau command masih belum terbaca, tutup PowerShell lalu buka lagi.

---

## 3. Verifikasi Tools

```powershell
code.cmd --version
git.exe --version

if (Get-Command py.exe -ErrorAction SilentlyContinue) {
    py.exe -3.12 --version
} else {
    python.exe --version
}

node.exe --version
npm.cmd --version
```

Jika memakai Docker:

```powershell
docker.exe --version
wsl.exe --version
```

Kalau Docker gagal karena WSL/virtualization diblokir warnet, jangan memaksa konfigurasi mesin. Kerjakan batch non-Docker atau pindah ke PC yang mendukung Docker.

---

## 4. Install VS Code Extensions

### Wajib

```powershell
code.cmd --install-extension ms-python.python
code.cmd --install-extension ms-python.vscode-pylance
code.cmd --install-extension dbaeumer.vscode-eslint
code.cmd --install-extension ms-azuretools.vscode-docker
```

### Opsional

```powershell
code.cmd --install-extension eamodio.gitlens
code.cmd --install-extension esbenp.prettier-vscode
code.cmd --install-extension ms-ossdata.vscode-pgsql
```

Tidak perlu menjadikan Cursor, Antigravity, Devin, Codex standalone, Cline, Claude extension, ZeroLimit, atau AI agent lain sebagai requirement resmi.

---

## 5. Folder Development

```powershell
New-Item -ItemType Directory -Force -Path C:\dev-vir | Out-Null
Set-Location C:\dev-vir
```

Jika tidak punya izin menulis ke `C:\dev-vir`, gunakan folder user profile.

---

# BAGIAN A — VIRALINMAS WEB / CONTROL PLANE

## 6. Clone `viralinmas-web`

```powershell
cd C:\dev-vir
git clone https://github.com/viralinmas/viralinmas-web.git
cd C:\dev-vir\viralinmas-web
```

Jika GitHub meminta autentikasi, gunakan browser / Git Credential Manager. Jangan taruh token di command.

---

## 7. Verifikasi Repository

```powershell
git status --short
git branch --show-current
git log --oneline -5
git remote -v
```

Jangan otomatis menjalankan `reset`, `rebase`, atau command destruktif.

---

## 8. Copy ENV Template Lokal

```powershell
cd C:\dev-vir\viralinmas-web

if ((Test-Path ".\.env.example") -and -not (Test-Path ".\.env")) {
    Copy-Item ".\.env.example" ".\.env"
}

if ((Test-Path ".\backend\.env.example") -and -not (Test-Path ".\backend\.env")) {
    Copy-Item ".\backend\.env.example" ".\backend\.env"
}

if ((Test-Path ".\frontend\.env.local.example") -and -not (Test-Path ".\frontend\.env.local")) {
    Copy-Item ".\frontend\.env.local.example" ".\frontend\.env.local"
}
```

Jangan copy nilai production ke PC warnet.

---

## 9. Setup Backend

Jangan bergantung pada `Activate.ps1`.

```powershell
cd C:\dev-vir\viralinmas-web\backend

if (-not (Test-Path ".\.venv")) {
    if (Get-Command py.exe -ErrorAction SilentlyContinue) {
        py.exe -3.12 -m venv .venv
    } else {
        python.exe -m venv .venv
    }
}

.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe --version
```

---

## 10. Setup Frontend

Gunakan `npm.cmd`, bukan `npm`.

```powershell
cd C:\dev-vir\viralinmas-web\frontend
npm.cmd ci
```

Verifikasi:

```powershell
node.exe --version
npm.cmd --version
Test-Path .\node_modules\.bin\next.cmd
```

---

## 11. Baca Source of Truth

```powershell
cd C:\dev-vir\viralinmas-web

Get-Content .\AGENTS.md
Get-Content .\docs\project\CURRENT_TASK.md
Get-Content .\docs\prd\VIRALINMAS_MASTER_PRD.md
Get-Content .\docs\prd\VIRALINMAS_MASTER_CHECKLIST.md
```

Urutan source of truth:
1. keputusan terbaru owner;
2. `AGENTS.md`;
3. `docs/project/CURRENT_TASK.md`;
4. Master PRD;
5. Master Checklist;
6. `docs/project/MIGRATION_PARITY.md`;
7. source code + automated tests;
8. archive = historical only.

---

## 12. Jalankan Backend Dev

Terminal khusus `BE-RUN`:

```powershell
cd C:\dev-vir\viralinmas-web\backend
$env:APP_ENV="development"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Endpoint dev:
```text
http://localhost:8000/docs
http://localhost:8000/api/v1/health
```

---

## 13. Jalankan Frontend Dev

Terminal khusus `FE-RUN`:

```powershell
cd C:\dev-vir\viralinmas-web\frontend
npm.cmd run dev
```

Dashboard:
```text
http://localhost:3000
```

---

# BAGIAN B — PAYMENT-BOT

Bagian khusus `payment-bot` tetap dipertahankan karena dokumen asalnya memang berasal dari repo bot. Repo aktif yang digunakan sekarang adalah `viralinmas/payment-bot`.

## 14. Clone Payment Bot

```powershell
cd C:\dev-vir
git clone https://github.com/viralinmas/payment-bot.git
cd C:\dev-vir\payment-bot

git status
git branch --show-current
git log --oneline -10
```

Sebelum mengubah bot, baca onboarding/task yang tersedia di repo tersebut, misalnya:
```text
README.md
AGENTS.md
docs/CURRENT_TASK.md
docs/AI_HANDOFF.md
```

---

## 15. Setup Payment Bot

```powershell
cd C:\dev-vir\payment-bot

if (-not (Test-Path ".\.venv")) {
    if (Get-Command py.exe -ErrorAction SilentlyContinue) {
        py.exe -3.12 -m venv .venv
    } else {
        python.exe -m venv .venv
    }
}

.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Copy env template hanya jika belum ada:

```powershell
if ((Test-Path ".\.env.example") -and -not (Test-Path ".\.env")) {
    Copy-Item ".\.env.example" ".\.env"
}
```

Isi hanya development/test values.

---

## 16. Payment Bot Preflight dan Test

```powershell
$env:TOKEN="test-only-not-a-real-token"

.\.venv\Scripts\python.exe scripts\check_payment_storage.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
```

Menjalankan bot live tetap membutuhkan development/test bot token yang valid.

---

## 17. Shared Repository Rule

Jika task `payment-bot` menyentuh schema, package, entitlement, blocklist, broadcast, deployment, atau migration PostgreSQL, cek juga repo sibling:

```text
C:\dev-vir\viralinmas-web
```

Migration PostgreSQL dibuat di web/control-plane, bukan di payment-bot.

---

# WORKFLOW CHATGPT / WORK / VS CODE

## 18. Pembagian Jobdesk

```text
ChatGPT Chat
= analysis / planning / architecture / audit / review / technical decision

ChatGPT Work
= local execution / edit file / run test / inspect diff / update CURRENT_TASK
  jika Work tersedia

VS Code
= source / terminal / owner review / Git commit / Git push

GitHub
= remote / source history / checkpoint
```

Saat Work limit, project tetap lanjut lewat Chat + VS Code.

---

## 19. Gaya Development Owner

Gunakan **incremental batch-based development**.

Default satu batch:
- satu feature slice; atau
- sekitar 2–5 file yang terkait.

Patch besar diperbolehkan jika scope jelas, coherent, testable, dan tidak rewrite area unrelated.

Prioritaskan kualitas dan ketelitian daripada kecepatan.

---

## 20. Validation Gate

Sebelum batch dianggap selesai:

```powershell
git diff --check
git status --short
git diff --stat
```

Lalu jalankan test relevan.

Bedakan level:
```text
CODED
AUTOMATED TESTED
LOCAL PASS
STAGING PASS
PRODUCTION VERIFIED
```

Setiap batch wajib direkap:
```text
SUDAH
PROSES
BELUM
```

---

## 21. Git Rules

Jangan:
```powershell
git add .
```

Stage file secara spesifik:

```powershell
git add path\file1.py
git add path\file2.py
```

Sebelum commit:

```powershell
git diff --cached --check
git status --short
git diff --cached --stat
```

Commit/push hanya setelah checkpoint owner.

---

# SAFETY

## 22. PC Warnet / Komputer Sementara

Jangan simpan atau gunakan:
- production Telegram token;
- production `.env`;
- production database URL;
- private key;
- Telegram session;
- database dump;
- recovery CSV;
- backup sensitif;
- credential permanent jika tidak diperlukan.

Setelah selesai:
1. pastikan perubahan approved sudah committed/pushed;
2. cek `git status`;
3. logout GitHub;
4. logout ChatGPT;
5. logout Chrome profile;
6. hapus `.env` lokal;
7. hapus checkout project bila komputer bukan milik sendiri;
8. hapus credential Git jika tersimpan;
9. cek active sessions dari perangkat tepercaya.

---

# QUICK START — VERSI SINGKAT

```text
1. Buka Chrome
2. Buka GitHub → repo VIRALINMAS
3. Buka START_HERE.md
4. Buka PowerShell
5. Install VS Code + Git + Python + Node + ChatGPT
6. Install Docker hanya jika batch membutuhkan PostgreSQL
7. Install VS Code extensions
8. Clone repo ke C:\dev-vir
9. Setup backend
10. npm.cmd ci frontend
11. Copy env template lokal
12. Baca CURRENT_TASK.md
13. Buka project di VS Code
14. Buka ChatGPT Chat
15. Lanjut batch aktif
```

Untuk membuka project:

```powershell
code.cmd C:\dev-vir\viralinmas-web
code.cmd C:\dev-vir\viralinmas-web\docs\project\CURRENT_TASK.md
```

---

# FINAL REMINDER

```text
Production DB    = NO
Telegram Live    = NO
Automatic Deploy = NO
Automatic Commit = NO
Automatic Push   = NO
```

Gunakan source of truth project dan lanjutkan hanya batch aktif.
