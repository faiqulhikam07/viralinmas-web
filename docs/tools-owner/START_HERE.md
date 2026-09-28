# VIRALINMAS — START HERE

Panduan praktis owner untuk **warnet / laptop teman / fresh Windows**.

Urutan kerja dibuat sengaja terpisah supaya mudah dibaca dan dicopy-paste:

1. install aplikasi
2. install extension VS Code
3. clone semua repo
4. install dependency per repo
5. verify
6. kerja
7. cleanup sebelum pulang

Untuk aturan AI/provider/model gunakan `AI_OPERATING_RULES.md`.
Untuk task aktif suatu repo, baca `docs/CURRENT_TASK.md` atau current-task canonical repo tersebut.

---

# 0. RULES PALING PENTING

- Root workspace: `C:\dev-vir`.
- Repo aktif yang biasa dibuka owner di warnet: **5 repo**.
- `C:\dev-vir` hanya container folder. **Jangan `git init` di root ini.**
- Setiap repo Python memakai `.venv` sendiri.
- Jangan membuat shared `C:\dev-vir\.venv`.
- Jangan install dependency project dengan global `pip`.
- Jangan copy/simpan `.env` production, DB dump production, SSH private key, token, API key, Telegram session, cookie, recovery material, atau credential production ke PC publik.
- Jangan menjalankan production migration, deploy, live Telegram/payment, restart service production, atau destructive action tanpa instruksi owner eksplisit.
- Git mutation tetap owner-only. Jangan `git add .`; stage exact path.
- Exact model/provider/combo 9Router hanya dibaca dari `AI_OPERATING_RULES.md`.

---

# 1. INSTALL APLIKASI

Buka **PowerShell as Administrator**.

```powershell
winget install --id Git.Git -e --accept-package-agreements --accept-source-agreements

winget install --id Microsoft.VisualStudioCode -e --accept-package-agreements --accept-source-agreements

winget install --id Python.Python.3.12 -e --accept-package-agreements --accept-source-agreements

winget install --id Python.Launcher -e --accept-package-agreements --accept-source-agreements

winget install --id OpenJS.NodeJS.LTS -e --accept-package-agreements --accept-source-agreements

winget install --id PostgreSQL.PostgreSQL.18 -e --accept-package-agreements --accept-source-agreements
```

PostgreSQL dapat meminta password saat install. Gunakan credential **LOCAL/DEV khusus PC tersebut**, jangan reuse password VPS/production.

Setelah selesai, **tutup PowerShell lalu buka lagi**.

Cek instalasi:

```powershell
git --version
py -3.12 --version
python --version
node --version
npm.cmd --version
code --version
psql --version
```

## Aplikasi yang tidak wajib saat bootstrap warnet

Install hanya jika task memang membutuhkan:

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

Browser ChatGPT cukup untuk Technical Lead.

---

# 2. INSTALL EXTENSION VS CODE

Jalankan setelah VS Code tersedia di PATH.

```powershell
code --install-extension ms-python.python --force
code --install-extension ms-python.vscode-pylance --force

code --install-extension dbaeumer.vscode-eslint --force
code --install-extension esbenp.prettier-vscode --force

code --install-extension kilocode.Kilo-Code --force

code --install-extension GitHub.copilot --force
code --install-extension GitHub.copilot-chat --force
```

Cek:

```powershell
code --list-extensions
```

Catatan:

- Tidak perlu install extension Tailwind khusus VIRALINMAS Web karena frontend saat ini tidak memakai Tailwind.
- VS Code Settings Sync boleh menyimpan profile/settings/extensions.
- Settings Sync **bukan** tempat `.env`, token, password, API key, SSH key, Telegram session, atau credential lain.

---

# 3. CLONE FULL 5 REPO

Buat workspace:

```powershell
New-Item -ItemType Directory -Force C:\dev-vir
Set-Location C:\dev-vir
```

Clone semua repo:

```powershell
git clone https://github.com/faiqulhikam07/viralinmas-web.git C:\dev-vir\viralinmas-web

git clone https://github.com/faiqulhikam07/payment-bot.git C:\dev-vir\payment-bot

git clone https://github.com/faiqulhikam07/media-bot.git C:\dev-vir\media-bot

git clone https://github.com/faiqulhikam07/menfess-bot.git C:\dev-vir\menfess

git clone https://github.com/faiqulhikam07/bot-postx.git C:\dev-vir\bot-postx
```

Clone private repo dapat meminta login GitHub pada clone pertama.

Hasil yang diharapkan:

```text
C:\dev-vir
├── viralinmas-web
├── payment-bot
├── media-bot
├── menfess
└── bot-postx
```

Canonical repo mapping:

| Domain | Local path | Remote |
|---|---|---|
| WEB | `C:\dev-vir\viralinmas-web` | `https://github.com/faiqulhikam07/viralinmas-web.git` |
| PAYMENT | `C:\dev-vir\payment-bot` | `https://github.com/faiqulhikam07/payment-bot.git` |
| MEDIA | `C:\dev-vir\media-bot` | `https://github.com/faiqulhikam07/media-bot.git` |
| MENFESS | `C:\dev-vir\menfess` | `https://github.com/faiqulhikam07/menfess-bot.git` |
| POSTX | `C:\dev-vir\bot-postx` | `https://github.com/faiqulhikam07/bot-postx.git` |

Jangan jalankan:

```powershell
git init C:\dev-vir
```

## 3.1 SINKRONISASI LAPTOP LOKAL SETELAH KERJA DI WARNET

Tujuan langkah ini adalah menyamakan laptop lokal dengan commit terbaru di GitHub tanpa menimpa perubahan lokal yang belum diamankan.

Cek dulu apakah semua repo lokal bersih:

```powershell
Set-Location C:\dev-vir\viralinmas-web
git status --short

Set-Location C:\dev-vir\payment-bot
git status --short

Set-Location C:\dev-vir\media-bot
git status --short

Set-Location C:\dev-vir\menfess
git status --short

Set-Location C:\dev-vir\bot-postx
git status --short
```

Lanjutkan hanya jika kelima command `git status --short` tidak mengeluarkan output. Jika ada `M`, `??`, atau perubahan lain, jangan pull dulu; amankan perubahan lokal tersebut.

Jika semua repo bersih, ambil commit terbaru dari GitHub:

```powershell
Set-Location C:\dev-vir\viralinmas-web
git pull --ff-only origin main

Set-Location C:\dev-vir\payment-bot
git pull --ff-only origin main

Set-Location C:\dev-vir\media-bot
git pull --ff-only origin main

Set-Location C:\dev-vir\menfess
git pull --ff-only origin main

Set-Location C:\dev-vir\bot-postx
git pull --ff-only origin main
```

Verifikasi hasil sinkronisasi:

```powershell
Set-Location C:\dev-vir\viralinmas-web
git status -sb

Set-Location C:\dev-vir\payment-bot
git status -sb

Set-Location C:\dev-vir\media-bot
git status -sb

Set-Location C:\dev-vir\menfess
git status -sb

Set-Location C:\dev-vir\bot-postx
git status -sb
```

Hasil ideal setiap repo menunjukkan `## main...origin/main` tanpa status `behind` dan tanpa file modified/untracked.

---

# 4. INSTALL DEPENDENCY PER REPO

Dependency dipasang **per repo**, bukan sekaligus secara global.

---

## 4.1 WEB — Backend

```powershell
Set-Location C:\dev-vir\viralinmas-web\backend

py -3.12 -m venv .venv

.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

Expected venv:

```text
C:\dev-vir\viralinmas-web\backend\.venv
```

---

## 4.2 WEB — Frontend

Frontend memiliki `package-lock.json`, jadi fresh clone memakai `npm ci`.

```powershell
Set-Location C:\dev-vir\viralinmas-web\frontend

npm.cmd ci
```

Tidak perlu menjalankan Docker hanya untuk memasang dependency.

---

## 4.3 PAYMENT BOT

```powershell
Set-Location C:\dev-vir\payment-bot

py -3.12 -m venv .venv

.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

Playwright Python package ikut dependency repo, tetapi browser Chromium **tidak perlu diunduh secara default**.

Hanya jika task Payment memang membutuhkan browser automation / Premium Profile UI:

```powershell
Set-Location C:\dev-vir\payment-bot
.\.venv\Scripts\python.exe -m playwright install chromium
```

---

## 4.4 MEDIA BOT

```powershell
Set-Location C:\dev-vir\media-bot

py -3.12 -m venv .venv

.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

Media tidak membutuhkan Node/npm untuk baseline repo saat ini.

---

## 4.5 MENFESS

```powershell
Set-Location C:\dev-vir\menfess

py -3.12 -m venv .venv

.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

Gunakan dependency PostgreSQL tambahan hanya jika task Menfess memang memerlukannya dan mengikuti file dependency canonical repo.

---

## 4.6 BOT-POSTX

`bot-postx` memakai `pyproject.toml`, bukan `requirements.txt` sebagai dependency utama.

Untuk workstation development gunakan editable install + dev dependency:

```powershell
Set-Location C:\dev-vir\bot-postx

py -3.12 -m venv .venv

.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pip check
```

Jangan mengganti command di atas dengan `pip install -r requirements.txt` kecuali repo nanti benar-benar menambahkan dan menetapkan file tersebut sebagai dependency canonical.

---

# 5. BUKA SEMUA REPO DI VS CODE

Gunakan window terpisah supaya context Kilo/agent tidak tercampur antar repo.

```powershell
code -n C:\dev-vir\viralinmas-web
code -n C:\dev-vir\payment-bot
code -n C:\dev-vir\media-bot
code -n C:\dev-vir\menfess
code -n C:\dev-vir\bot-postx
```

---

# 6. READY CHECK

Jalankan setelah setup selesai.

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
    "menfess",
    "bot-postx"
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
    "C:\dev-vir\menfess\.venv\Scripts\python.exe",
    "C:\dev-vir\bot-postx\.venv\Scripts\python.exe"
)

foreach ($python in $pythons) {
    if (Test-Path $python) {
        & $python --version
        & $python -m pip check
    }
    else {
        Write-Warning "Missing: $python"
    }
}

Write-Host "`n=== VS CODE EXTENSIONS ===" -ForegroundColor Cyan

code --list-extensions |
Select-String -Pattern "ms-python.python|ms-python.vscode-pylance|dbaeumer.vscode-eslint|esbenp.prettier-vscode|kilocode.Kilo-Code|GitHub.copilot|GitHub.copilot-chat"
```

---

# 7. WEB LOCAL DATABASE — HANYA JIKA WEB AKAN DIJALANKAN

Setup warnet di atas hanya memasang PostgreSQL dan dependency.

Setup tersebut **tidak**:

- membuat `.env` production
- memasukkan secret
- menjalankan migration production
- mengambil production database

Gunakan local/dev credential saja.

Contoh membuat database development:

```powershell
psql -U postgres -c "CREATE DATABASE viralinmas_dev;"
```

Konfigurasi koneksi development:

```text
C:\dev-vir\viralinmas-web\backend\.env
```

Gunakan variable dari `.env.example`. Jangan commit `.env` asli.

Setelah local `.env` benar-benar siap:

```powershell
Set-Location C:\dev-vir\viralinmas-web\backend

.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m scripts.seed_dev_owner
```

Jangan menjalankan migration production sebagai bagian fresh-PC setup.

---

# 8. RUN WEB LOCAL

Backend:

```powershell
Set-Location C:\dev-vir\viralinmas-web\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend:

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

# 9. TEST / VALIDATION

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

## Payment / Media / Menfess

Gunakan automated test canonical repo/task. Jika baseline repo menggunakan pytest:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## Bot-PostX

```powershell
Set-Location C:\dev-vir\bot-postx
.\.venv\Scripts\python.exe -m pytest -q
```

Jangan memakai live Telegram, production payment, production DB, atau production migration sebagai test rutin jika mock/fake/staging/offline harness masih dapat digunakan.

---

# 10. GIT CHECKPOINT READ-ONLY

```powershell
$repos = @(
    "C:\dev-vir\viralinmas-web",
    "C:\dev-vir\payment-bot",
    "C:\dev-vir\media-bot",
    "C:\dev-vir\menfess",
    "C:\dev-vir\bot-postx"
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
- Sebelum menghapus workspace warnet, pastikan WIP penting sudah aman di remote.

---

# 11. VS CODE / AI WORKFLOW

Baseline lokal:

```text
VS Code
  → Kilo Code / GitHub Copilot sesuai pilihan owner
  → 9Router jika task membutuhkan gateway
  → executor/model dipilih owner sesuai AI_OPERATING_RULES.md
```

9Router adalah model gateway, bukan source of truth project.

Runtime location, endpoint, tunnel, provider credential, dan deployed combo bersifat dinamis. Verifikasi lewat task VPS/infrastructure jika dibutuhkan.

Jangan menyimpan provider credential permanen di PC publik.
Jangan menduplikasi exact daftar model/provider/combo 9Router ke file ini.

---

# 12. SEBELUM PULANG DARI WARNET

## 12.1 Audit repo dulu

```powershell
$repos = @(
    "viralinmas-web",
    "payment-bot",
    "media-bot",
    "menfess",
    "bot-postx"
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

## 12.2 Cleanup lokal

Jalankan **hanya setelah owner memastikan pekerjaan penting sudah aman di GitHub**.

```powershell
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
# Jika akun Windows juga dipakai pemilik PC, history mereka ikut terhapus.
try {
    $history = (Get-PSReadLineOption).HistorySavePath

    Set-PSReadLineOption -HistorySaveStyle SaveNothing
    [Microsoft.PowerShell.PSConsoleReadLine]::ClearHistory()
    Clear-History
    Remove-Item $history -Force -ErrorAction SilentlyContinue
}
catch {}

Set-Clipboard -Value ""

Write-Host "`n=== VERIFY CLEANUP ===" -ForegroundColor Cyan

Write-Host "Workspace C:\dev-vir exists?"
Test-Path "C:\dev-vir"

Write-Host "`nStored credential yang masih match project/GitHub:"
cmdkey /list |
Select-String -Pattern "github|faiqulhikam07|viralinmas" -CaseSensitive:$false
```

Jangan menghapus seluruh `.ssh`, browser profile, Credential Manager, atau data Windows lain secara membabi-buta karena dapat menjadi milik pemilik PC/warnet.

## 12.3 Logout manual

Logout akun yang benar-benar dipakai, misalnya:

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

# 13. QUICK CHECKLIST

```text
[ ] PowerShell Administrator dipakai saat install aplikasi
[ ] Git tersedia
[ ] VS Code tersedia
[ ] Python 3.12 tersedia
[ ] Node/npm tersedia
[ ] PostgreSQL 18 tersedia bila Web akan dijalankan
[ ] Extension VS Code yang dibutuhkan sudah terpasang
[ ] Semua 5 repo ada di C:\dev-vir
[ ] Tidak ada shared C:\dev-vir\.venv
[ ] Web backend memiliki backend\.venv
[ ] Payment memiliki .venv
[ ] Media memiliki .venv
[ ] Menfess memiliki .venv
[ ] Bot-PostX memiliki .venv
[ ] Dependency tiap repo terpasang dengan command repo masing-masing
[ ] AGENTS.md + CURRENT_TASK repo relevan dibaca sebelum coding
[ ] Git branch/HEAD/status dicek sebelum coding
[ ] Tidak ada production secret yang ditinggalkan di PC publik
[ ] Test sesuai task PASS sebelum checkpoint
[ ] Owner melakukan Git mutation setelah PASS
[ ] Sebelum pulang, WIP penting sudah aman di remote
[ ] Logout akun owner
[ ] Hapus C:\dev-vir setelah aman
[ ] Bersihkan credential/session/history yang memang milik owner
```

---

# 14. SIGNATURE SAFETY

- Jangan expose/commit env asli, token, password, private key, cookie, Telegram session, DB dump, recovery material, atau data user.
- Jangan sentuh production DB, live Telegram/payment, VPS deploy/restart, migration production, atau destructive action tanpa izin owner eksplisit.
- Jangan melakukan Git mutation tanpa instruksi owner untuk exact action.
- Jangan `git add .`; stage exact path.
- Owner adalah final authority.
- Bila authority, contract, atau data-safety ambigu: stop dan eskalasi ke owner.
