# VIRALINMAS — START HERE

Panduan praktis owner untuk **warnet / laptop teman / fresh Windows**: install tool, clone seluruh repo aktif, setup dependency, kerja, lalu bersihkan PC sebelum pulang.

Untuk aturan kerja AI/provider/model yang berubah-ubah, baca `AI_OPERATING_RULES.md`.
Untuk task aktif Web, baca `docs/CURRENT_TASK.md`.

---

# 0. RULES PALING PENTING

- Root workspace: `C:\dev-vir`.
- Owner biasanya membuka **semua 4 repo aktif** di warnet.
- `C:\dev-vir` hanya container folder: **jangan `git init`, jangan shared `.venv`, jangan global `pip install` untuk project**.
- Masing-masing repo Python punya `.venv` sendiri.
- Jangan copy/simpan `.env` production, DB dump production, SSH private key, token, API key, Telegram session, cookie, recovery material, atau credential production ke PC publik.
- Jangan menjalankan production migration, deploy, live Telegram/payment, restart service production, atau destructive action tanpa instruksi owner yang eksplisit.
- Git mutation tetap owner-only. Jangan `git add .`; stage exact path.
- Exact model/provider/combo 9Router hanya dibaca dari `AI_OPERATING_RULES.md`; jangan diduplikasi ke file ini.

---

# 1. ONE-CLICK WARNET BOOTSTRAP

## Tujuan

Satu blok PowerShell untuk menyiapkan workstation VIRALINMAS dari Windows fresh/warnet:

- Git
- VS Code
- Python 3.12 + Python Launcher
- Node.js LTS
- PostgreSQL 18
- VS Code extensions minimum
- clone seluruh repo aktif
- `.venv` per repo Python
- install dependency bot
- setup dependency Web backend/frontend
- verify software + repo
- buka semua repo di VS Code

> Jalankan **PowerShell as Administrator**.
> Installer tertentu (terutama PostgreSQL) dapat tetap meminta interaksi/password lokal. Gunakan credential **LOCAL/DEV**, jangan reuse production credential.
> Clone private repo dapat meminta login GitHub pada clone pertama.

```powershell
# ============================================================
# VIRALINMAS — WARNET ONE-CLICK BOOTSTRAP
# ============================================================

$ErrorActionPreference = "Continue"

Write-Host "`n==========================================" -ForegroundColor Cyan
Write-Host " VIRALINMAS WARNET BOOTSTRAP" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan

# ------------------------------------------------------------
# 1. INSTALL SOFTWARE
# ------------------------------------------------------------

Write-Host "`n=== 1/8 INSTALL SOFTWARE ===" -ForegroundColor Cyan

$packages = @(
    "Git.Git",
    "Microsoft.VisualStudioCode",
    "Python.Python.3.12",
    "Python.Launcher",
    "OpenJS.NodeJS.LTS",
    "PostgreSQL.PostgreSQL.18"
)

foreach ($pkg in $packages) {
    Write-Host "`n>>> $pkg" -ForegroundColor Yellow

    winget install `
        --id $pkg `
        --exact `
        --accept-package-agreements `
        --accept-source-agreements
}

# ------------------------------------------------------------
# 2. REFRESH PATH
# ------------------------------------------------------------

Write-Host "`n=== 2/8 REFRESH PATH ===" -ForegroundColor Cyan

$env:Path = (
    [System.Environment]::GetEnvironmentVariable("Path", "Machine") +
    ";" +
    [System.Environment]::GetEnvironmentVariable("Path", "User")
)

$pgBin = "C:\Program Files\PostgreSQL\18\bin"
if (Test-Path $pgBin) {
    $env:Path += ";$pgBin"
}

$codeCandidates = @(
    "$env:LOCALAPPDATA\Programs\Microsoft VS Code\bin",
    "C:\Program Files\Microsoft VS Code\bin"
)

if (-not (Get-Command code -ErrorAction SilentlyContinue)) {
    foreach ($candidate in $codeCandidates) {
        if (Test-Path $candidate) {
            $env:Path += ";$candidate"
            break
        }
    }
}

# ------------------------------------------------------------
# 3. INSTALL MINIMUM VS CODE EXTENSIONS
# ------------------------------------------------------------

Write-Host "`n=== 3/8 VS CODE EXTENSIONS ===" -ForegroundColor Cyan

$extensions = @(
    "ms-python.python",
    "ms-python.vscode-pylance",
    "dbaeumer.vscode-eslint",
    "esbenp.prettier-vscode",
    "kilocode.Kilo-Code"
)

foreach ($ext in $extensions) {
    Write-Host ">>> $ext" -ForegroundColor Yellow

    if (Get-Command code -ErrorAction SilentlyContinue) {
        code --install-extension $ext --force
    }
    else {
        Write-Warning "VS Code CLI belum tersedia pada PATH. Extension $ext belum dipasang."
    }
}

# ------------------------------------------------------------
# 4. CREATE WORKSPACE ROOT
# ------------------------------------------------------------

Write-Host "`n=== 4/8 CREATE WORKSPACE ===" -ForegroundColor Cyan

New-Item -ItemType Directory -Force -Path "C:\dev-vir" | Out-Null
Set-Location "C:\dev-vir"

# C:\dev-vir hanya container folder.
# JANGAN git init di sini.
# JANGAN membuat shared .venv di sini.
# JANGAN pip install global untuk dependency project.

# ------------------------------------------------------------
# 5. CLONE ALL ACTIVE REPOSITORIES
# ------------------------------------------------------------

Write-Host "`n=== 5/8 CLONE REPOSITORIES ===" -ForegroundColor Cyan

$repos = @(
    @{
        Name = "viralinmas-web"
        Url  = "https://github.com/faiqulhikam07/viralinmas-web.git"
    },
    @{
        Name = "payment-bot"
        Url  = "https://github.com/faiqulhikam07/payment-bot.git"
    },
    @{
        Name = "media-bot"
        Url  = "https://github.com/faiqulhikam07/media-bot.git"
    },
    @{
        Name = "menfess"
        Url  = "https://github.com/faiqulhikam07/menfess-bot.git"
    }
)

foreach ($repo in $repos) {
    $repoPath = "C:\dev-vir\$($repo.Name)"

    if (Test-Path $repoPath) {
        Write-Host "SKIP: $($repo.Name) sudah ada" -ForegroundColor DarkGray
    }
    else {
        Write-Host "CLONE: $($repo.Name)" -ForegroundColor Yellow
        git clone $repo.Url $repoPath
    }
}

# ------------------------------------------------------------
# 6. SETUP PYTHON BOT REPOSITORIES
# ------------------------------------------------------------

Write-Host "`n=== 6/8 SETUP PYTHON BOTS ===" -ForegroundColor Cyan

$botRepos = @(
    "payment-bot",
    "media-bot",
    "menfess"
)

foreach ($repo in $botRepos) {
    $repoPath = "C:\dev-vir\$repo"

    Write-Host "`n>>> SETUP $repo" -ForegroundColor Yellow

    if (!(Test-Path $repoPath)) {
        Write-Warning "$repoPath tidak ditemukan."
        continue
    }

    Set-Location $repoPath

    if (!(Test-Path ".venv")) {
        py -3.12 -m venv .venv
    }

    $python = ".\.venv\Scripts\python.exe"

    if (Test-Path $python) {
        & $python -m pip install --upgrade pip

        if (Test-Path "requirements.txt") {
            & $python -m pip install -r requirements.txt
            & $python -m pip check
        }
    }
    else {
        Write-Warning "$repo .venv gagal dibuat / python tidak ditemukan."
    }
}

# ------------------------------------------------------------
# 7. SETUP WEB DEPENDENCIES
# ------------------------------------------------------------

Write-Host "`n=== 7/8 SETUP VIRALINMAS WEB ===" -ForegroundColor Cyan

$web = "C:\dev-vir\viralinmas-web"

if (Test-Path $web) {
    Set-Location $web

    Set-ExecutionPolicy `
        -Scope Process `
        -ExecutionPolicy Bypass `
        -Force

    if (Test-Path ".\scripts\setup-dev.ps1") {
        Write-Host "Running canonical scripts\setup-dev.ps1..." -ForegroundColor Yellow
        .\scripts\setup-dev.ps1
    }
    else {
        Write-Warning "setup-dev.ps1 tidak ditemukan — fallback manual."

        Set-Location "$web\backend"

        if (!(Test-Path ".venv")) {
            py -3.12 -m venv .venv
        }

        if (Test-Path ".\.venv\Scripts\python.exe") {
            .\.venv\Scripts\python.exe -m pip install --upgrade pip
            .\.venv\Scripts\python.exe -m pip install -r requirements.txt
            .\.venv\Scripts\python.exe -m pip check
        }

        Set-Location "$web\frontend"
        npm.cmd install
    }
}

# ------------------------------------------------------------
# 8. VERIFY MACHINE + REPOS
# ------------------------------------------------------------

Write-Host "`n=== 8/8 VERIFY ===" -ForegroundColor Cyan

Write-Host "`n--- SOFTWARE ---" -ForegroundColor Yellow

git --version
py -3.12 --version
node --version
npm.cmd --version
code --version

if (Get-Command psql -ErrorAction SilentlyContinue) {
    psql --version
}
else {
    Write-Warning "psql belum tersedia pada PATH."
}

Write-Host "`n--- REPOSITORIES ---" -ForegroundColor Yellow

foreach ($repo in $repos) {
    $repoPath = "C:\dev-vir\$($repo.Name)"

    if (Test-Path "$repoPath\.git") {
        Write-Host "`n[$($repo.Name)]" -ForegroundColor Cyan

        git -C $repoPath branch --show-current
        git -C $repoPath log -1 --oneline

        $status = git -C $repoPath status --short
        if ($status) {
            $status
        }
        else {
            Write-Host "WORKTREE CLEAN" -ForegroundColor Green
        }
    }
}

Write-Host "`n==========================================" -ForegroundColor Green
Write-Host " VIRALINMAS WARNET BASE READY" -ForegroundColor Green
Write-Host " Workspace: C:\dev-vir" -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Green

Set-Location "C:\dev-vir"

if (Get-Command code -ErrorAction SilentlyContinue) {
    code `
        "C:\dev-vir\viralinmas-web" `
        "C:\dev-vir\payment-bot" `
        "C:\dev-vir\media-bot" `
        "C:\dev-vir\menfess"
}
```

---

# 2. HASIL WORKSPACE YANG DIHARAPKAN

```text
C:\dev-vir
├── viralinmas-web
│   └── backend\.venv
├── payment-bot
│   └── .venv
├── media-bot
│   └── .venv
└── menfess
    └── .venv
```

Tidak boleh ada shared venv seperti:

```text
C:\dev-vir\.venv
```

Canonical repo mapping:

| Domain | Local path | Remote |
|---|---|---|
| WEB | `C:\dev-vir\viralinmas-web` | `https://github.com/faiqulhikam07/viralinmas-web.git` |
| PAYMENT | `C:\dev-vir\payment-bot` | `https://github.com/faiqulhikam07/payment-bot.git` |
| MEDIA | `C:\dev-vir\media-bot` | `https://github.com/faiqulhikam07/media-bot.git` |
| MENFESS | `C:\dev-vir\menfess` | `https://github.com/faiqulhikam07/menfess-bot.git` |

---

# 3. SOFTWARE DAN EXTENSION BASELINE

## Software warnet

Default bootstrap memasang:

```text
Git
Visual Studio Code
Python 3.12
Python Launcher
Node.js LTS
PostgreSQL 18
```

Tool berikut **tidak wajib dipasang pada bootstrap warnet** kecuali task membutuhkannya:

```text
Docker Desktop
DBeaver
Postman
GitHub CLI
GitLens
Antigravity
OpenCode Desktop
Freebuff Desktop
ChatGPT Desktop
```

Browser ChatGPT boleh digunakan untuk Technical Lead tanpa memasang aplikasi desktop.

## VS Code extensions minimum

```text
ms-python.python
ms-python.vscode-pylance
dbaeumer.vscode-eslint
esbenp.prettier-vscode
kilocode.Kilo-Code
```

Tidak perlu memasang banyak extension sekaligus. Tambahkan extension lain hanya ketika repo/task benar-benar memerlukannya.

VS Code Settings Sync boleh menyimpan profile/settings/extensions, tetapi **bukan** `.env`, token, password, API key, SSH key, Telegram session, atau credential lain.

---

# 4. READY CHECK — SATU BLOK

Jalankan bila ingin memastikan workstation dan seluruh repo masih siap.

```powershell
Write-Host "`n=== SOFTWARE ===" -ForegroundColor Cyan

git --version
py -3.12 --version
node --version
npm.cmd --version
code --version

if (Get-Command psql -ErrorAction SilentlyContinue) {
    psql --version
}
else {
    Write-Warning "psql belum tersedia pada PATH."
}

Write-Host "`n=== REPOSITORIES ===" -ForegroundColor Cyan

$repos = @(
    "viralinmas-web",
    "payment-bot",
    "media-bot",
    "menfess"
)

foreach ($repo in $repos) {
    $path = "C:\dev-vir\$repo"

    Write-Host "`n--- $repo ---" -ForegroundColor Yellow

    if (Test-Path "$path\.git") {
        git -C $path branch --show-current
        git -C $path log -1 --oneline
        git -C $path status --short
    }
    else {
        Write-Warning "$path bukan Git repo / belum diclone."
    }
}

Write-Host "`n=== PYTHON ENV ===" -ForegroundColor Cyan

$pythons = @(
    "C:\dev-vir\viralinmas-web\backend\.venv\Scripts\python.exe",
    "C:\dev-vir\payment-bot\.venv\Scripts\python.exe",
    "C:\dev-vir\media-bot\.venv\Scripts\python.exe",
    "C:\dev-vir\menfess\.venv\Scripts\python.exe"
)

foreach ($python in $pythons) {
    if (Test-Path $python) {
        & $python --version
    }
    else {
        Write-Warning "Missing: $python"
    }
}

Write-Host "`n=== VS CODE EXTENSIONS ===" -ForegroundColor Cyan

code --list-extensions |
Select-String -Pattern "ms-python.python|ms-python.vscode-pylance|dbaeumer.vscode-eslint|esbenp.prettier-vscode|kilocode.Kilo-Code"
```

---

# 5. WEB LOCAL DATABASE — HANYA BILA WEB AKAN DIJALANKAN

Bootstrap hanya memasang PostgreSQL. Bootstrap **tidak membuat `.env`, tidak memasukkan secret, tidak menjalankan migration, dan tidak membuat database otomatis**.

Gunakan local/dev credential saja.

Contoh membuat database development:

```powershell
psql -U postgres -c "CREATE DATABASE viralinmas_dev;"
```

Konfigurasi koneksi melalui:

```text
C:\dev-vir\viralinmas-web\backend\.env
```

Gunakan nama variable dari `.env.example`. Jangan commit `.env` asli.

Setelah local `.env` siap:

```powershell
Set-Location C:\dev-vir\viralinmas-web\backend

.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m scripts.seed_dev_owner
```

Jangan menjalankan migration production sebagai bagian dari fresh-PC setup.

---

# 6. RUN WEB LOCAL

Terminal backend:

```powershell
Set-Location C:\dev-vir\viralinmas-web\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Terminal frontend:

```powershell
Set-Location C:\dev-vir\viralinmas-web\frontend
npm.cmd run dev
```

Local URL:

```text
Frontend: http://localhost:3000
API:      http://127.0.0.1:8000
```

---

# 7. TEST / VALIDATION

## Web backend

```powershell
Set-Location C:\dev-vir\viralinmas-web\backend
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m alembic check
```

## Web frontend

```powershell
Set-Location C:\dev-vir\viralinmas-web\frontend
npm.cmd run lint
npm.cmd run build
```

## Bot Python

Gunakan test command milik repo/task tersebut. Jika `pytest` tersedia, baseline umum:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Jangan menggunakan live Telegram, production payment, production DB, atau production migration sebagai test rutin jika executor masih bisa menguji dengan mock/fake/staging/offline harness.

---

# 8. GIT CHECKPOINT

Read-only check yang aman:

```powershell
$repos = @(
    "C:\dev-vir\viralinmas-web",
    "C:\dev-vir\payment-bot",
    "C:\dev-vir\media-bot",
    "C:\dev-vir\menfess"
)

foreach ($repo in $repos) {
    Write-Host "`n=== $repo ===" -ForegroundColor Cyan

    git -C $repo branch --show-current
    git -C $repo rev-parse --short HEAD
    git -C $repo status --short
    git -C $repo diff --check
    git -C $repo diff --stat
    git -C $repo diff --name-status
    git -C $repo diff --cached --stat
    git -C $repo diff --cached --name-status
}
```

Aturan Git:

- Executor tidak melakukan Git mutation.
- Owner menjalankan stage/commit/push/merge.
- Jangan `git add .`.
- Setelah PASS, stage exact path.
- Sebelum pulang dari warnet, pastikan WIP penting benar-benar sudah aman di remote sebelum menghapus repo lokal.

---

# 9. VS CODE / AI WORKFLOW

Default lokal:

```text
VS Code
  → extension coding minimum
  → Kilo Code bila digunakan
  → 9Router bila task membutuhkan gateway
  → executor/model dipilih owner sesuai AI_OPERATING_RULES.md
```

9Router adalah model gateway, bukan source of truth project.

Runtime location, endpoint, tunnel, provider credential, dan deployed combo dapat berubah. Verifikasi melalui task VPS/infrastructure bila dibutuhkan. Jangan menyimpan provider credential permanen di PC publik.

Jangan menyalin exact daftar model/provider/combo 9Router ke file ini.

---

# 10. SEBELUM PULANG DARI WARNET

## 10.1 Audit repo dulu

Jalankan ini **sebelum menghapus workspace**:

```powershell
$repos = @(
    "viralinmas-web",
    "payment-bot",
    "media-bot",
    "menfess"
)

foreach ($repo in $repos) {
    $path = "C:\dev-vir\$repo"

    if (Test-Path "$path\.git") {
        Write-Host "`n--- $repo ---" -ForegroundColor Yellow

        git -C $path branch --show-current
        git -C $path rev-parse --short HEAD
        git -C $path status --short
        git -C $path log -1 --oneline
    }
}

Write-Host "`nSTOP: jangan hapus C:\dev-vir jika ada pekerjaan penting yang belum aman di GitHub." -ForegroundColor Red
```

## 10.2 Cleanup lokal

Jalankan **hanya setelah owner memastikan pekerjaan penting sudah aman di GitHub**.

```powershell
# ============================================================
# VIRALINMAS — WARNET LOCAL CLEANUP
# ============================================================

# Hapus workspace project lokal.
Remove-Item -Recurse -Force "C:\dev-vir" -ErrorAction SilentlyContinue

# Hapus GitHub credentials yang diketahui berasal dari workflow owner.
$gitCredentials = @(
    "LegacyGeneric:target=git:https://github.com",
    "LegacyGeneric:target=gh:github.com:viralinmas",
    "LegacyGeneric:target=git:https://faiqulhikam07@github.com"
)

foreach ($credential in $gitCredentials) {
    cmdkey /delete:$credential 2>$null
}

# Hapus PowerShell history akun Windows yang sedang digunakan.
# CATATAN: bila akun Windows ini juga dipakai pemilik PC, history mereka ikut terhapus.
try {
    $history = (Get-PSReadLineOption).HistorySavePath

    Set-PSReadLineOption -HistorySaveStyle SaveNothing
    [Microsoft.PowerShell.PSConsoleReadLine]::ClearHistory()
    Clear-History
    Remove-Item $history -Force -ErrorAction SilentlyContinue
}
catch {}

# Bersihkan clipboard.
Set-Clipboard -Value ""

Write-Host "`n=== VERIFY CLEANUP ===" -ForegroundColor Cyan

Write-Host "Workspace C:\dev-vir exists?"
Test-Path "C:\dev-vir"

Write-Host "`nStored credential yang masih match project/GitHub:"
cmdkey /list |
Select-String -Pattern "github|faiqulhikam07|viralinmas" -CaseSensitive:$false

Write-Host "`nLOCAL CLEANUP SELESAI" -ForegroundColor Green
```

Jangan menghapus seluruh `.ssh`, seluruh browser profile, seluruh Credential Manager, atau data Windows lain secara membabi-buta karena dapat menjadi milik pemilik PC/warnet.

## 10.3 Logout manual

Sebelum meninggalkan PC publik, logout akun yang benar-benar dipakai, misalnya:

```text
GitHub
ChatGPT / OpenAI
Google / Gmail
VS Code / Settings Sync
Kilo/provider AI
Netlify
domain/VPS provider
payment gateway
layanan lain yang dibuka selama sesi
```

Jika memakai browser profile milik warnet/orang lain, jangan hapus seluruh profile. Logout akun owner satu per satu dan bersihkan hanya credential/session milik owner.

---

# 11. QUICK CHECKLIST

```text
[ ] PowerShell dijalankan as Administrator untuk bootstrap
[ ] Git tersedia
[ ] VS Code tersedia
[ ] Python 3.12 tersedia
[ ] Node/npm tersedia
[ ] PostgreSQL 18 tersedia bila Web akan dijalankan
[ ] Semua 4 repo ada di C:\dev-vir
[ ] Tidak ada shared C:\dev-vir\.venv
[ ] Web backend memiliki backend\.venv
[ ] Payment memiliki .venv
[ ] Media memiliki .venv
[ ] Menfess memiliki .venv
[ ] Dependency repo terpasang
[ ] AGENTS.md + CURRENT_TASK domain relevan dibaca
[ ] Git branch/HEAD/status dicek sebelum coding
[ ] Tidak ada production secret yang ditinggalkan di PC publik
[ ] Test sesuai task PASS sebelum checkpoint
[ ] Owner melakukan Git mutation setelah PASS
[ ] Sebelum pulang: WIP penting sudah aman di remote
[ ] Logout akun owner
[ ] Hapus C:\dev-vir setelah aman
[ ] Bersihkan credential/session/history yang memang milik owner
```

---

# 12. SIGNATURE SAFETY

- Jangan expose/commit env asli, token, password, private key, cookie, Telegram session, DB dump, recovery material, atau data user.
- Jangan sentuh production DB, live Telegram/payment, VPS deploy/restart, migration production, atau destructive action tanpa izin owner eksplisit.
- Jangan melakukan Git mutation tanpa instruksi owner untuk exact action.
- Jangan `git add .`; stage exact path.
- Owner adalah final authority.
- Bila authority, contract, atau data-safety ambigu: stop dan eskalasi ke owner.