# VIRALINMAS — START HERE
## Setup Fresh PC / Warnet sampai Siap Mulai Kerja

Dokumen ini adalah panduan utama ketika owner pindah ke PC baru, warnet, laptop teman,
atau Windows fresh install.

Target akhir:

```text
Chrome
  → GPT Chat
  → Technical Lead / Orchestrator / Reviewer

ChatGPT Windows
  → GPT Work lokal
  → Workspace audit / substantial local executor

VS Code + Kilo Code
  → VIR Daily / VIR Heavy / VIR Heavy Max

GitHub Copilot di VS Code
  → lightweight coding assistant

VS Code
  → source + terminal + manual review + Git control

GitHub
  → remote source history + checkpoint + continuity

Windows / warnet
  → SSH tunnel / approved private path
  → SumoPod 127.0.0.1:20128
  → 9Router model gateway
```

Empat project aktif:

| Project | Local path | Remote dari audit lokal |
|---|---|---|
| Web | `C:\dev-vir\viralinmas-web` | `https://github.com/faiqulhikam07/viralinmas-web.git` |
| Payment | `C:\dev-vir\payment-bot` | `https://github.com/faiqulhikam07/payment-bot.git` |
| Media | `C:\dev-vir\media-bot` | `https://github.com/faiqulhikam07/media-bot.git` |
| Menfess | `C:\dev-vir\menfess` | `https://github.com/faiqulhikam07/menfess-bot.git` |

Default hanya clone dan buka **satu** project yang sedang dikerjakan. Tidak
semua repo harus ada pada PC yang sama.

Flow canonical:

1. Buat atau buka `C:\dev-vir`.
2. Pilih satu project.
3. Clone hanya repo tersebut bila belum ada.
4. Buka repo di VS Code.
5. Baca `AGENTS.md`.
6. Baca `docs/CURRENT_TASK.md`.
7. Cek status, branch, HEAD, dan remote secara read-only.
8. Setup dependency hanya untuk repo tersebut.
9. Implement satu scope yang disetujui.
10. Jalankan targeted test sesuai risiko.
11. Review diff, status, dan secret/runtime-data boundary.
12. Owner melakukan Git checkpoint setelah PASS.

Jangan membuat `.git` di `C:\dev-vir`.

---

# 0. ATURAN SAFETY

PC warnet dianggap komputer sementara.

Jangan:
- membawa `.env` production;
- menggunakan production database;
- memasukkan bot token production;
- memasukkan Telegram session;
- menyimpan SSH/private key;
- menyalin database dump production;
- mengaktifkan Telegram live tanpa approval;
- menjalankan deploy production;
- menggunakan `git add .`;
- force push / destructive reset;
- menyimpan password production di source atau docs.

Development harus memakai data dan credential lokal/dev.

Bedakan status:

```text
CODED
AUTOMATED TESTED
LOCAL PASS
STAGING PASS
PRODUCTION VERIFIED
```

Jangan menyebut DONE/STAGING/PRODUCTION tanpa evidence.

---

# 1. SOFTWARE YANG DIBUTUHKAN

Wajib:

```text
Chrome
Git for Windows
VS Code
Python 3.12 x64
Node.js
PostgreSQL
ChatGPT Windows
```

PostgreSQL diperlukan untuk local development VIRALINMAS karena backend development
menggunakan database lokal `viralinmas_dev`.

Fresh-PC validation September 2026 berhasil memakai PostgreSQL 18 lokal.

Kondisional:

```text
Docker Desktop
```

Install Docker hanya ketika batch aktif memang membutuhkan container atau Docker-specific test.

Opsional:

```text
WinSCP
Telegram Desktop
GitLens
PostgreSQL VS Code extension
GitHub Copilot (publisher: GitHub)
```

---

# 2. JIKA `winget` TIDAK ADA

Cek:

```powershell
winget --version
```

Jika tidak dikenali, jangan berhenti. Gunakan installer offline/Drive owner atau installer
resmi vendor untuk Git, VS Code, Python 3.12, Node.js, PostgreSQL, dan ChatGPT Windows.

Setelah install, tutup terminal lama lalu buka PowerShell baru agar PATH ter-refresh.

---

# 3. VERIFY SOFTWARE

```powershell
git --version
code --version

if (Get-Command py.exe -ErrorAction SilentlyContinue) {
    py -3.12 --version
}
else {
    python --version
}

node --version
npm.cmd --version

Get-Service -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -match "postgres" -or $_.DisplayName -match "postgres" } |
    Select-Object Name,Status,DisplayName

Test-NetConnection 127.0.0.1 -Port 5432 |
    Select-Object ComputerName,RemotePort,TcpTestSucceeded
```

Target: Git, VS Code, Python 3.12, Node/npm tersedia; PostgreSQL Running; port 5432 True.

---

# 4. INSTALL EXTENSION VS CODE

```powershell
code --install-extension ms-python.python
code --install-extension ms-python.vscode-pylance
code --install-extension dbaeumer.vscode-eslint
code --install-extension GitHub.copilot
```

Opsional:

```powershell
code --install-extension eamodio.gitlens
code --install-extension esbenp.prettier-vscode
code --install-extension ms-ossdata.vscode-pgsql
```

Docker extension hanya jika Docker dipakai:

```powershell
code --install-extension ms-azuretools.vscode-docker
```

GitHub Copilot dipakai owner sebagai bantuan ringan untuk autocomplete, menjelaskan
kode, edit kecil/lokal, dan error ringan. Install extension resmi dari publisher
GitHub lalu login dengan account owner yang memiliki akses repo. GPT Chat tetap
Technical Lead/Reviewer; GPT Work lokal atau VIR Heavy menangani pekerjaan lokal
yang lebih besar.
Copilot bukan source of truth. Jangan menjalankan Copilot agent bersamaan dengan
Work/Luna pada file yang sama; hanya satu AI executor boleh mengedit repo pada satu
waktu. Commit dan push tetap dilakukan owner. Jangan izinkan AI menulis secret atau
`.env`. Pada PC warnet, sign out GitHub/Copilot dan bersihkan credential sesuai
langkah cleanup di tutorial ini setelah selesai.

---

# 5. VS CODE PROFILE — VIRALINMAS DEV

Gunakan profile VS Code bernama **VIRALINMAS DEV** sebagai default untuk semua
new windows. Profile ini berisi Kilo Code dan semua development extensions.

Jika Kilo tidak muncul di folder/project tertentu:
1. Cek active VS Code profile — pastikan **VIRALINMAS DEV**.
2. Buka VS Code Command Palette → `Profiles: Switch Profile` → pilih VIRALINMAS DEV.

Project folders **tidak wajib** berada di `C:\dev-vir` agar Kilo bisa bekerja.
Kilo bekerja di folder mana pun selama profile aktif benar.

---

# 6. VS CODE SETTINGS SYNC

Settings Sync diaktifkan menggunakan GitHub account utama owner (`faiqulhikam07`).

### Cara kerja

Settings Sync menyinkronkan profile, extensions, editor settings, keyboard
shortcuts, dan UI preferences antar PC yang login dengan akun GitHub yang sama.

### Perbedaan penting

VS Code Settings Sync account dan Git commit identity adalah **konsep terpisah**.

- **Settings Sync** = login GitHub di VS Code untuk sinkronisasi profile/settings.
- **Git identity** = `user.name` / `user.email` di Git config.

Cek Git identity:

```powershell
git config --global user.name
git config --global user.email
```

### Setup PC baru via Settings Sync

```text
1. Install VS Code
2. Sign in to VS Code using GitHub (faiqulhikam07)
3. Enable Settings Sync
4. Select/wait for VIRALINMAS DEV profile
5. Wait for extensions/settings to sync
6. Clone/open satu repository yang sedang dikerjakan
7. Verify Kilo Code is enabled
```

---

# 7. NEW PC / WARNET WORKFLOW

Checklist ketika bekerja di PC baru atau warnet:

```text
1. Install/open VS Code
2. Sign in with owner's GitHub account (faiqulhikam07)
3. Enable Settings Sync
4. Activate VIRALINMAS DEV profile
5. Verify Kilo Code is enabled
6. Clone hanya repository yang sedang dikerjakan
7. Gunakan local/dev config hanya bila task memerlukannya; jangan copy
   production `.env` atau database production
8. Connect to 9Router melalui SSH tunnel/private path bila Kilo digunakan
9. Work only after verifying correct repo/branch
10. Before leaving shared/public PC:
    - sign out of GitHub/VS Code
    - remove cloned private repos if required
    - remove local .env/secrets
    - remove SSH/private credentials
    - clear any manually stored 9Router/provider credentials
    - do not leave browser sessions logged in
```

---

# 8. WHAT SETTINGS SYNC MAY RESTORE

```text
- VS Code profile (VIRALINMAS DEV)
- extensions
- editor settings
- keyboard shortcuts
- UI preferences
```

---

# 9. WHAT MUST NOT BE TREATED AS SYNCED SECRETS

Settings Sync **tidak** menyinkronkan dan **tidak boleh** digunakan untuk:

```text
- .env
- Telegram bot tokens
- database passwords
- API keys
- SSH private keys
- production credentials
- 9Router provider OAuth/session credentials
```

Semua secret di atas harus dikonfigurasi manual di setiap PC.

---

# 10. BUAT DEV ROOT

```powershell
New-Item -ItemType Directory -Force -Path C:\dev-vir | Out-Null
cd C:\dev-vir
```

`C:\dev-vir` adalah layout default, bukan syarat mutlak. Jangan menjalankan `git init`
di sini. Project tidak wajib berada di bawah `C:\dev-vir` untuk Kilo/Settings Sync.

---

# 11. CLONE PROJECT YANG SEDANG DIKERJAKAN

Daftar repository canonical ada di
[`../workspace/PROJECT_INDEX.md`](../workspace/PROJECT_INDEX.md). Pilih tepat
satu command:

```powershell
Set-Location C:\dev-vir
git clone https://github.com/faiqulhikam07/viralinmas-web.git

Set-Location C:\dev-vir
git clone https://github.com/faiqulhikam07/payment-bot.git

Set-Location C:\dev-vir
git clone https://github.com/faiqulhikam07/media-bot.git

Set-Location C:\dev-vir
git clone https://github.com/faiqulhikam07/menfess-bot.git
```

Jangan jalankan command clone untuk folder yang sudah ada. Bila folder target
ada tetapi bukan Git repo yang diharapkan, STOP dan review; jangan overwrite.

Verify:

```powershell
Set-Location C:\dev-vir\<folder-repo-yang-dipilih>

git status --short
git branch --show-current
git log -1 --oneline
git remote -v
```

Fresh clone normalnya berada pada default branch dan clean. Cocokkan remote
dengan tabel di atas; feature task dapat memakai branch lain setelah owner
memilihnya.

---

# 12. BUKA PROJECT DI VS CODE

```powershell
Set-Location C:\dev-vir\<folder-repo-yang-dipilih>
code .
```

Untuk Web, gunakan terminal backend, frontend, dan check. Untuk bot, terminal
run dan check biasanya cukup. Section setup Web yang rinci setelah ini hanya
berlaku bila project terpilih adalah `viralinmas-web`; untuk bot, ikuti README
dan docs canonical repo tersebut.

Contoh terminal Web:

```text
Terminal 1 = BE-RUN
Terminal 2 = FE-RUN
Terminal 3 = DEV/CHECK
```

DEV/CHECK dipakai untuk setup, migration, seed, test, Git, dan command dari GPT Chat.

---

# 13. COPY ENV TEMPLATE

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

git status --short
```

Jangan copy `.env` production dan jangan paste isi `.env` ke Chat.

---

# 14. BACKEND VIRTUALENV

```powershell
cd C:\dev-vir\viralinmas-web\backend

if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    if (Get-Command py.exe -ErrorAction SilentlyContinue) {
        py -3.12 -m venv .venv
    }
    else {
        python -m venv .venv
    }
}

.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Tidak perlu menjalankan `Activate.ps1`.

---

# 15. FRONTEND DEPENDENCIES

```powershell
cd C:\dev-vir\viralinmas-web\frontend

if (-not (Test-Path ".\package-lock.json")) {
    throw "STOP: frontend/package-lock.json tidak ditemukan."
}

npm.cmd ci
```

Gunakan `npm.cmd`, bukan `npm`, untuk menghindari masalah `npm.ps1` di warnet.

---

# 16. SETUP POSTGRESQL LOCAL DEV

Target:

```text
host     = 127.0.0.1
port     = 5432
database = viralinmas_dev
APP_ENV  = development
```

Cek:

```powershell
Test-NetConnection 127.0.0.1 -Port 5432 |
    Select-Object ComputerName,RemotePort,TcpTestSucceeded
```

Cari `psql.exe`:

```powershell
$psql = Get-ChildItem "C:\Program Files\PostgreSQL" `
    -Filter psql.exe `
    -Recurse `
    -ErrorAction SilentlyContinue |
    Select-Object -First 1 -ExpandProperty FullName

$psql
```

---

# 17. CREATE DATABASE `viralinmas_dev`

```powershell
cd C:\dev-vir\viralinmas-web\backend

$psql = Get-ChildItem "C:\Program Files\PostgreSQL" `
    -Filter psql.exe `
    -Recurse `
    -ErrorAction SilentlyContinue |
    Select-Object -First 1 -ExpandProperty FullName

if (-not $psql) {
    throw "psql.exe tidak ditemukan."
}

$secure = Read-Host "Password PostgreSQL local DEV" -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)

try {
    $pgPassword = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
    $env:PGPASSWORD = $pgPassword

    $dbExists = & $psql `
        -h 127.0.0.1 `
        -p 5432 `
        -U postgres `
        -d postgres `
        -tAc "SELECT 1 FROM pg_database WHERE datname='viralinmas_dev';"

    if ($LASTEXITCODE -ne 0) {
        throw "Login PostgreSQL gagal."
    }

    if ([string]::IsNullOrWhiteSpace($dbExists)) {
        & $psql `
            -h 127.0.0.1 `
            -p 5432 `
            -U postgres `
            -d postgres `
            -c "CREATE DATABASE viralinmas_dev;"

        if ($LASTEXITCODE -ne 0) {
            throw "Gagal membuat database viralinmas_dev."
        }

        Write-Host "Database viralinmas_dev dibuat."
    }
    else {
        Write-Host "Database viralinmas_dev sudah ada."
    }
}
finally {
    $env:PGPASSWORD = $null
    if ($ptr -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
    }
}
```

Jangan memanggil `.Trim()` pada hasil query sebelum memastikan nilainya bukan `$null`.

---

# 18. CONFIGURE `backend/.env`

Username DEV owner default owner:

```text
masvir
```

Password DEV harus dibuat lokal dan minimum 12 karakter. Jangan simpan password aktual di docs.

Gunakan script berikut agar database password tidak dicetak:

```powershell
cd C:\dev-vir\viralinmas-web\backend

$secure = Read-Host "Password PostgreSQL local DEV" -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)

try {
    $pgPassword = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
    $encodedPassword = [System.Uri]::EscapeDataString($pgPassword)
    $dbUrl = "postgresql+psycopg://postgres:$encodedPassword@127.0.0.1:5432/viralinmas_dev"

    function Set-DotEnvValue {
        param([string]$Path,[string]$Key,[string]$Value)

        $lines = @()
        if (Test-Path $Path) { $lines = @(Get-Content $Path) }

        $pattern = '^\s*' + [regex]::Escape($Key) + '='
        $found = $false

        $newLines = foreach ($line in $lines) {
            if ($line -match $pattern) {
                "$Key=$Value"
                $found = $true
            } else {
                $line
            }
        }

        if (-not $found) { $newLines += "$Key=$Value" }

        Set-Content -Path $Path -Value $newLines -Encoding UTF8
    }

    Set-DotEnvValue ".\.env" "APP_ENV" "development"
    Set-DotEnvValue ".\.env" "DATABASE_URL" $dbUrl
    Set-DotEnvValue ".\.env" "DEV_OWNER_USERNAME" "masvir"

    $devOwnerPassword = Read-Host "DEV owner password lokal (minimal 12 karakter)"
    if ($devOwnerPassword.Length -lt 12) {
        throw "DEV owner password minimal 12 karakter."
    }

    Set-DotEnvValue ".\.env" "DEV_OWNER_PASSWORD" $devOwnerPassword
    Set-DotEnvValue ".\.env" "TELEGRAM_LIVE_EXECUTION" "false"
    Set-DotEnvValue ".\.env" "TELEGRAM_TRANSACTION_EXECUTION_ENABLED" "false"
    Set-DotEnvValue ".\.env" "TELEGRAM_MEMBERSHIP_EXECUTION_ENABLED" "false"
    Set-DotEnvValue ".\.env" "TELEGRAM_BROADCAST_EXECUTION_ENABLED" "false"
    Set-DotEnvValue ".\.env" "TELEGRAM_HEALTHCHECK_ENABLED" "false"

    Write-Host "backend/.env local DEV configured."
}
finally {
    $pgPassword = $null
    $dbUrl = $null
    if ($ptr -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
    }
}
```

Jangan `git add backend/.env`.

---

# 19. LOAD BACKEND ENV KE TERMINAL

```powershell
cd C:\dev-vir\viralinmas-web\backend

Get-Content .\.env | ForEach-Object {
    $line = $_.Trim()

    if ($line -and -not $line.StartsWith("#") -and $line.Contains("=")) {
        $parts = $line.Split("=", 2)
        $name = $parts[0].Trim()
        $value = $parts[1].Trim().Trim('"').Trim("'")
        Set-Item -Path "Env:$name" -Value $value
    }
}

Write-Host "APP_ENV:" $env:APP_ENV
Write-Host "DEV_OWNER_USERNAME configured:" (-not [string]::IsNullOrWhiteSpace($env:DEV_OWNER_USERNAME))
Write-Host "DEV_OWNER_PASSWORD configured:" (-not [string]::IsNullOrWhiteSpace($env:DEV_OWNER_PASSWORD))
```

Target:

```text
APP_ENV: development
DEV_OWNER_USERNAME configured: True
DEV_OWNER_PASSWORD configured: True
```

---

# 20. ALEMBIC + SEED DEV OWNER

```powershell
cd C:\dev-vir\viralinmas-web\backend

.\.venv\Scripts\python.exe -m alembic upgrade head

if ($LASTEXITCODE -ne 0) {
    throw "STOP: Alembic gagal."
}

.\.venv\Scripts\python.exe -m scripts.seed_dev_owner

if ($LASTEXITCODE -ne 0) {
    throw "STOP: seed DEV owner gagal."
}
```

Seed dev owner dilarang pada `APP_ENV=production`.

---

# 21. RUN BACKEND + FRONTEND

Buka 3 terminal VS Code.

Terminal 1 — BE-RUN:

```powershell
cd C:\dev-vir\viralinmas-web\backend
```

Load `.env` seperti Tahap 14, lalu jalankan exact command backend development yang berlaku
pada repository/README menggunakan Python venv.

Terminal 2 — FE-RUN:

```powershell
cd C:\dev-vir\viralinmas-web\frontend
npm.cmd run dev
```

Terminal 3 — DEV/CHECK:

```powershell
cd C:\dev-vir\viralinmas-web
```

---

# 22. TEST DEV LOGIN

Buka frontend pada alamat yang ditampilkan `npm.cmd run dev`.

Gunakan DEV owner hasil seed.

Jika login gagal, cek:

```text
PostgreSQL Running
5432 reachable
viralinmas_dev exists
Alembic sukses
seed_dev_owner sukses
BE sudah direstart setelah env berubah
```

---

# 23. FINAL PRE-WORK CHECK

```powershell
cd C:\dev-vir\viralinmas-web

git status --short
git branch --show-current
git log --oneline -7
git remote -v

Write-Host "`n===== SOFTWARE ====="
git --version
code --version

if (Get-Command py.exe -ErrorAction SilentlyContinue) {
    py -3.12 --version
}
else {
    python --version
}

node --version
npm.cmd --version

Write-Host "`n===== POSTGRES ====="
Test-NetConnection 127.0.0.1 -Port 5432 |
    Select-Object ComputerName,RemotePort,TcpTestSucceeded
```

Ready-to-work berarti repo, dependencies, PostgreSQL, database, migration, seed, BE-RUN,
FE-RUN, dan login DEV semuanya berfungsi.

---

# 24. GPT CHAT — CHROME

Prompt pembuka:

```text
Lanjutkan VIRALINMAS.

Kamu adalah GPT Chat / Technical Lead / Orchestrator / Reviewer.

Repository:
faiqulhikam07/viralinmas-web

Baca sendiri aturan dan task terbaru:
- AGENTS.md
- docs/CURRENT_TASK.md
- docs/tools-owner/AI_OPERATING_RULES.md
- docs/tools-owner/START_HERE.md
- Master PRD
- Master Checklist
- MIGRATION_PARITY.md jika relevan

Pahami kondisi project dahulu.
Jangan mengulang batch yang sudah selesai.

Tentukan satu checkpoint/batch berikutnya berdasarkan source of truth.
Berikan PowerShell copy-paste-ready jika owner harus menjalankan command.
Nilai hasil hanya dari evidence nyata.

GPT Work Desktop akan menjadi Local Executor bila diperlukan.

Mulai dengan:
SUDAH
PROSES
BELUM
```

---

# 25. GPT WORK — CHATGPT WINDOWS

Prompt pembuka:

```text
Lanjutkan VIRALINMAS.

Kamu adalah GPT Work / Local Executor.

Repository lokal:
C:\dev-vir\viralinmas-web

Baca sendiri jobdesk dan task terbaru dari:
- AGENTS.md
- docs/CURRENT_TASK.md
- docs/tools-owner/AI_OPERATING_RULES.md
- docs/tools-owner/START_HERE.md
- Master PRD
- Master Checklist

Sebelum edit:
- git status
- git branch --show-current
- git log --oneline -7

Kerjakan hanya batch aktif yang sudah jelas dari GPT Chat/owner.
Jangan broaden scope.
Jangan git add .
Jangan commit/push.
Jangan deploy.
Jangan production DB.
Jangan Telegram live.
Jangan reset/overwrite local changes.

Setelah bekerja laporkan:
- changed files
- test + hasil
- git diff --check
- git status --short
- git diff --stat
- SUDAH / PROSES / BELUM

STOP sebelum commit/push.
```

---

# 26. WORKFLOW KERJA HARIAN

```text
Chrome / GPT Chat
        ↓
baca GitHub + source of truth
        ↓
tentukan batch + acceptance criteria
        ↓
ChatGPT Windows / GPT Work
        ↓
inspect/edit/test lokal
        ↓
hasil Work / terminal
        ↓
kembali ke GPT Chat
        ↓
review PASS / FAIL
        ↓
owner / VS Code
        ↓
stage path-spesifik
        ↓
commit
        ↓
push
        ↓
GitHub = checkpoint baru
```

Jika GPT Work limit:

```text
GPT Chat → PowerShell → owner jalankan → kirim output → GPT Chat review
```

---

# 27. GIT RULES

Sebelum commit:

```powershell
git diff --check
git status --short
git diff --stat
```

Stage path-spesifik:

```powershell
git add path\file1
git add path\file2
```

Jangan gunakan:

```powershell
git add .
```

---

# 28. DOCKER — HANYA JIKA BATCH MEMBUTUHKAN

Jangan install Docker hanya karena project pernah memakai Docker.

Jika dibutuhkan:

```powershell
docker --version
docker compose version
```

Jika warnet memblokir WSL/virtualization/admin, STOP Docker-specific task dan gunakan mesin
yang mendukung.

---

# 29. 9ROUTER

### Status saat ini

- 9Router berjalan di **SumoPod** melalui PM2 menurut context owner terbaru.
- Gateway bind internal `127.0.0.1:20128`; jangan expose ke public interface.
- Client Windows/warnet memakai SSH tunnel atau approved private path.
- Restricted tunnel user masih **PLANNED / UNVERIFIED**.
- Current combos:

```text
vir-daily
vir-heavy
vir-heavy-max
```

Topology:

```text
Windows / warnet
→ SSH tunnel / approved private path
→ SumoPod
→ 127.0.0.1:20128
→ 9Router
```

9Router adalah model gateway, bukan agent dan bukan source of truth. Jangan
menyimpan provider credential pada PC warnet. Root SSH tidak boleh menjadi
daily dashboard credential. `C:\dev-vir\RUN-9ROUTER.cmd` hanya local fallback /
historical helper, bukan current primary topology.

---

# 30. SEBELUM PULANG DARI WARNET

Pastikan checkpoint penting sudah di-commit/push.

```powershell
cd C:\dev-vir\viralinmas-web
git status --short
git log --oneline -5
```

Setelah remote aman:
- sign out of GitHub/VS Code;
- logout ChatGPT Chrome;
- logout ChatGPT Windows;
- logout Google/Drive bila dipakai;
- hapus credential browser;
- hapus `.env` lokal;
- hapus folder project setelah source penting aman di remote;
- hapus SSH/private credentials;
- hapus manual 9Router/provider credentials bila disimpan;
- jangan tinggalkan browser sessions logged in;
- jangan tinggalkan password manager/session login.

---

# 31. CHECKLIST CEPAT

```text
[ ] Git dan VS Code tersedia
[ ] Satu project dipilih: Web / Payment / Media / Menfess
[ ] Repo terpilih sudah diclone/dibuka
[ ] AGENTS.md dibaca
[ ] docs/CURRENT_TASK.md dibaca
[ ] status, branch, HEAD, dan remote sudah diperiksa
[ ] dependency repo terpilih sudah disiapkan
[ ] hanya local/dev config yang digunakan
[ ] production .env/database tidak disalin
[ ] root SSH credential tidak disimpan
[ ] targeted validation repo terpilih sudah direncanakan/dijalankan sesuai task
[ ] diff/status/security boundary direview
[ ] owner Git checkpoint dilakukan hanya setelah PASS
[ ] WIP penting tidak ditinggalkan hanya di PC warnet
[ ] logout dan cleanup public-PC selesai sebelum pulang
```

Tambahan hanya bila project terpilih adalah Web:

```text
[ ] Python 3.12, Node/npm, dan PostgreSQL development tersedia
[ ] backend/.venv dan frontend dependencies siap
[ ] viralinmas_dev serta local development env siap
[ ] Alembic/seed/backend/frontend/login DEV divalidasi sesuai task
```

Jika semua bagian penting lolos:

```text
VIRALINMAS FRESH-PC / WARNET SETUP = READY
```
