# VIRALINMAS — START HERE

Panduan praktis owner untuk **fresh Windows / warnet / laptop teman / PC baru**.

Tujuan file ini: owner cukup mengikuti urutan dari atas tanpa harus mengingat setup dari percakapan lama.

Untuk aturan AI/provider/model gunakan `AI_OPERATING_RULES.md`.
Untuk task aktif suatu repo, baca current-task canonical repo tersebut.

---

# 0. ALUR BESAR — KAPAN SETUP APA

Gunakan urutan ini.

```text
PC BARU / FRESH WINDOWS
↓
1. Pastikan WinGet tersedia dan ter-register
2. Install aplikasi dasar + Telegram Desktop
3. Refresh PATH lalu verifikasi Git/Python/Node/VS Code/PostgreSQL
4. Siapkan SSH HANYA jika butuh VPS/SSH
   - utamakan Windows OpenSSH bila tersedia
   - fallback ke SSH bawaan Git bila Windows Capability gagal
5. Install extension VS Code
6. Set/verifikasi Git identity owner + clone repo
7. Install dependency per repo
8. Buka C:\dev-vir di VS Code lokal
9. Ready check
↓
SETIAP MULAI KERJA
10. Sync repo yang akan dikerjakan
11. Jalankan test sesuai task
12. Coding dengan Kilo/agent
↓
HANYA JIKA TASK MENYENTUH VPS
13. Buka terminal VPS lewat SSH di terminal VS Code lokal
↓
SEBELUM PULANG DARI WARNET / LAPTOP PINJAMAN
14. Pastikan WIP aman di remote
15. Logout + cleanup credential/session milik owner
```

Yang penting:

- **Setup aplikasi dilakukan sekali per PC.**
- `.venv` dan dependency dibuat **per repo** setelah clone.
- SSH tidak wajib untuk coding lokal. Siapkan saat owner memang perlu akses VPS.
- Normal workflow owner adalah **VS Code lokal + Kilo + terminal lokal + terminal SSH VPS dalam satu window**.
- Jangan memakai VS Code Remote-SSH untuk workflow normal hanya karena ingin membuka shell VPS.

---

# 1. RULES PALING PENTING

- Root workspace: `C:\dev-vir`.
- Repo aktif owner: **5 repo**.
- `C:\dev-vir` hanya container folder. **Jangan `git init` di root ini.**
- Setiap repo Python memakai `.venv` sendiri.
- Jangan membuat shared `C:\dev-vir\.venv`.
- Jangan install dependency project dengan global `pip`.
- Jangan copy/simpan `.env` production, DB dump production, SSH private key, token, API key, Telegram session, cookie, recovery material, atau credential production ke PC publik.
- Jangan menjalankan production migration, deploy, live Telegram/payment, restart service production, atau destructive action tanpa instruksi owner eksplisit.
- Jangan `git add .`; stage exact path.
- Exact model/provider/combo 9Router hanya dibaca dari `AI_OPERATING_RULES.md`.
- `/root/viralinmas/` adalah area production. SSH login bukan izin untuk mengubah production.

---

# 2. FRESH WINDOWS — INSTALL APLIKASI DASAR

## 2.1 Baseline Windows

Tutorial ini mendukung:

```text
Windows 10 22H2 64-bit
atau
Windows 11 64-bit
```

Windows PowerShell bawaan Windows sudah cukup. PowerShell 7 boleh, tetapi tidak wajib.

Untuk tahap install aplikasi / Windows Capability, gunakan:

```text
Windows PowerShell → Run as Administrator
```

Setelah aplikasi terpasang, coding sehari-hari tidak perlu selalu Administrator.

---

## 2.2 Cek WinGet DULU

Jalankan:

```powershell
winget --version
```

### Jika WinGet tersedia

Lanjut ke bagian **2.3 Install aplikasi**.

### Jika `winget` tidak dikenal tetapi App Installer sudah ada

Cek dulu:

```powershell
Get-AppxPackage Microsoft.DesktopAppInstaller
```

Jika package `Microsoft.DesktopAppInstaller` muncul dan `Status : Ok`, register ulang package untuk user Windows aktif:

```powershell
Add-AppxPackage -RegisterByFamilyName -MainPackage Microsoft.DesktopAppInstaller_8wekyb3d8bbwe
```

Lalu cek:

```powershell
winget --version
```

Kasus warnet dapat memiliki App Installer yang sudah terpasang tetapi command `winget` belum ter-register pada user Windows yang sedang dipakai.

### Jika App Installer belum ada

Buka Microsoft Store:

```powershell
start ms-windows-store://pdp/?ProductId=9NBLGGH4NNS1
```

Di Microsoft Store:

```text
App Installer
→ Install / Update
```

Setelah selesai:

1. tutup CMD/PowerShell;
2. buka terminal baru;
3. cek lagi:

```powershell
winget --version
winget source list
```

Jangan lanjut menjalankan command `winget install ...` sebelum `winget --version` berhasil.

---

## 2.3 Install aplikasi

Gunakan source `winget` secara eksplisit. Ini menghindari bootstrap gagal hanya karena source `msstore` bermasalah, termasuk error certificate seperti `0x8a15005e`.

```powershell
winget install --id Git.Git -e --source winget --accept-package-agreements --accept-source-agreements

winget install --id Microsoft.VisualStudioCode -e --source winget --accept-package-agreements --accept-source-agreements

winget install --id Python.Python.3.12 -e --source winget --accept-package-agreements --accept-source-agreements

winget install --id Python.Launcher -e --source winget --accept-package-agreements --accept-source-agreements

winget install --id OpenJS.NodeJS.LTS -e --source winget --accept-package-agreements --accept-source-agreements

winget install --id PostgreSQL.PostgreSQL.18 -e --source winget --accept-package-agreements --accept-source-agreements

winget install --id Telegram.TelegramDesktop -e --source winget --accept-package-agreements --accept-source-agreements
```

PostgreSQL dapat meminta password saat install. Gunakan credential **LOCAL/DEV khusus PC tersebut**, jangan reuse password VPS/production.

### Setelah install: refresh PATH dulu

Installer dapat berhasil tetapi PowerShell yang sudah terbuka masih memakai PATH lama.

Tanpa reinstall, refresh PATH terminal aktif:

```powershell
$env:Path = [Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [Environment]::GetEnvironmentVariable("Path","User")
```

Lalu cek:

```powershell
git --version
python --version
py --version
node --version
npm.cmd --version
code --version
psql --version
winget --version
winget list --id Telegram.TelegramDesktop -e
```

Jika Git/Python/Node/VS Code masih tidak dikenal, **tutup semua PowerShell/CMD/VS Code lalu buka lagi** sebelum memutuskan install gagal.

`psql` sering membutuhkan PATH tambahan; lihat bagian 2.5.

---

## 2.4 Jika `npm` diblokir PowerShell

Gejala umum:

```text
npm.ps1 cannot be loaded because running scripts is disabled on this system
```

Cara paling aman untuk warnet/laptop pinjaman: gunakan executable CMD-nya tanpa mengubah Execution Policy:

```powershell
npm.cmd --version
```

Untuk project VIRALINMAS, command di tutorial memang boleh menggunakan `npm.cmd`.

Jika ini PC owner / akun Windows development dan owner memang ingin command `npm` biasa bekerja di PowerShell, boleh set:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

Pilih `Y`, lalu:

```powershell
npm --version
```

Jangan mengubah Execution Policy seluruh machine hanya untuk npm.

---

## 2.5 Jika PostgreSQL terpasang tetapi `psql` tidak dikenal

Cek file canonical PostgreSQL 18:

```powershell
Test-Path "C:\Program Files\PostgreSQL\18\bin\psql.exe"
```

Jika `True`, test langsung:

```powershell
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" --version
```

Untuk terminal saat ini saja:

```powershell
$env:Path += ";C:\Program Files\PostgreSQL\18\bin"
psql --version
```

Jika ini PC owner / akun development dan ingin PATH permanen untuk user tersebut:

```powershell
$pgPath = "C:\Program Files\PostgreSQL\18\bin"
$userPath = [Environment]::GetEnvironmentVariable("Path","User")

if (($userPath -split ";") -notcontains $pgPath) {
    [Environment]::SetEnvironmentVariable(
        "Path",
        ($userPath.TrimEnd(";") + ";" + $pgPath),
        "User"
    )
}
```

Lalu tutup PowerShell/VS Code dan buka lagi.

Pada warnet/laptop pinjaman, temporary PATH biasanya cukup dan meninggalkan perubahan sistem lebih sedikit.

---

## 2.6 SSH untuk VPS — Windows OpenSSH atau fallback Git SSH

SSH **tidak wajib** untuk coding lokal karena clone repo di tutorial menggunakan HTTPS.

Siapkan SSH saat owner perlu salah satu ini:

```text
- login VPS dari terminal
- SSH tunnel
- Git remote berbasis SSH yang memang diperlukan
```

### Opsi A — Windows OpenSSH Client

Cek dulu:

```powershell
Test-Path "C:\Windows\System32\OpenSSH\ssh.exe"
Get-WindowsCapability -Online -Name OpenSSH.Client~~~~0.0.1.0
```

Jika status:

```text
State : NotPresent
```

buka **PowerShell as Administrator**, lalu:

```powershell
Add-WindowsCapability -Online -Name OpenSSH.Client~~~~0.0.1.0
```

Verifikasi:

```powershell
Get-WindowsCapability -Online -Name OpenSSH.Client~~~~0.0.1.0
Test-Path "C:\Windows\System32\OpenSSH\ssh.exe"
```

Jika file `ssh.exe` sudah ada tetapi command belum dikenal di terminal aktif:

```powershell
$env:Path += ";C:\Windows\System32\OpenSSH"
ssh -V
```

### Opsi B — fallback ke SSH bawaan Git

Pada beberapa PC warnet, `Add-WindowsCapability` dapat gagal/timeout dengan pesan seperti:

```text
The service did not respond to the start or control request in a timely fashion.
```

Jangan retry tanpa henti. Karena Git for Windows sudah menjadi dependency dasar, cek SSH bawaan Git:

```powershell
Test-Path "C:\Program Files\Git\usr\bin\ssh.exe"
```

Jika `True`:

```powershell
& "C:\Program Files\Git\usr\bin\ssh.exe" -V
```

Aktifkan untuk terminal saat ini:

```powershell
$env:Path += ";C:\Program Files\Git\usr\bin"
ssh -V
```

Jika PC owner / akun development dan ingin path Git SSH permanen untuk user tersebut:

```powershell
$sshPath = "C:\Program Files\Git\usr\bin"
$userPath = [Environment]::GetEnvironmentVariable("Path","User")

if (($userPath -split ";") -notcontains $sshPath) {
    [Environment]::SetEnvironmentVariable(
        "Path",
        ($userPath.TrimEnd(";") + ";" + $sshPath),
        "User"
    )
}
```

Tutup VS Code/PowerShell dan buka lagi setelah perubahan PATH permanen.

### Login pertama ke VPS

Setelah `ssh -V` berhasil:

```powershell
ssh root@<VPS_IP>
```

Pada PC baru, SSH dapat menampilkan prompt authenticity/fingerprint karena host belum ada di `known_hosts`. Pastikan alamat VPS memang benar sebelum menjawab `yes`.

Jangan menulis password VPS, private key, atau fingerprint yang belum diverifikasi ke source/docs/chat publik.

---

## 2.7 Aplikasi yang tidak wajib saat bootstrap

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

# 3. INSTALL EXTENSION VS CODE

Jalankan setelah `code --version` berhasil.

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

- Copilot bersifat optional jika owner sedang tidak memakainya.
- Tidak perlu extension Tailwind khusus VIRALINMAS Web karena frontend saat ini tidak memakai Tailwind.
- VS Code Settings Sync boleh menyimpan profile/settings/extensions.
- Settings Sync **bukan** tempat `.env`, token, password, API key, SSH key, Telegram session, atau credential lain.

---

# 4. GIT IDENTITY + CLONE FULL 5 REPO

## 4.1 Git identity owner

Nama setting yang dimaksud adalah **Git identity**: `user.name` dan `user.email`.

Ini dipakai sebagai identitas author/committer pada commit Git. Ini **bukan** username/password login GitHub untuk clone/push; autentikasi GitHub HTTPS ditangani terpisah oleh browser/Git Credential Manager saat diperlukan.

Cek identity yang sedang aktif:

```powershell
git config --global --get user.name
git config --global --get user.email
```

Untuk owner VIRALINMAS pada fresh PC/warnet, set identity commit owner yang terverifikasi dari repository:

```powershell
git config --global user.name "faiqulhikam07"
git config --global user.email "92206585+faiqulhikam07@users.noreply.github.com"
```

Verifikasi:

```powershell
Write-Host "Git name : $(git config --global --get user.name)"
Write-Host "Git email: $(git config --global --get user.email)"
```

Expected:

```text
Git name : faiqulhikam07
Git email: 92206585+faiqulhikam07@users.noreply.github.com
```

Gunakan GitHub noreply email agar commit tetap terhubung ke akun GitHub tanpa menulis email pribadi biasa ke commit publik.

Pada warnet/laptop pinjaman, identity ini dibersihkan lagi pada bagian **15.2 Cleanup lokal** setelah pekerjaan sudah aman di remote.

## 4.2 Clone full 5 repo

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

Hasil:

```text
C:\dev-vir
├── viralinmas-web
├── payment-bot
├── media-bot
├── menfess
└── bot-postx
```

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

---

# 5. INSTALL DEPENDENCY PER REPO

Dependency dipasang **per repo**, bukan global.

## 5.1 WEB — Backend

```powershell
Set-Location C:\dev-vir\viralinmas-web\backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

Expected:

```text
C:\dev-vir\viralinmas-web\backend\.venv
```

## 5.2 WEB — Frontend

```powershell
Set-Location C:\dev-vir\viralinmas-web\frontend
npm.cmd ci
```

Frontend memiliki `package-lock.json`, jadi fresh clone memakai `npm ci`.

## 5.3 PAYMENT BOT

```powershell
Set-Location C:\dev-vir\payment-bot
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

Playwright browser Chromium hanya dipasang jika task Payment benar-benar membutuhkannya:

```powershell
Set-Location C:\dev-vir\payment-bot
.\.venv\Scripts\python.exe -m playwright install chromium
```

## 5.4 MEDIA BOT

```powershell
Set-Location C:\dev-vir\media-bot
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

## 5.5 MENFESS

```powershell
Set-Location C:\dev-vir\menfess
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

Gunakan dependency PostgreSQL tambahan hanya jika task Menfess memerlukannya dan mengikuti file dependency canonical repo.

## 5.6 BOT-POSTX

`bot-postx` memakai `pyproject.toml` sebagai dependency utama.

```powershell
Set-Location C:\dev-vir\bot-postx
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pip check
```

---

# 6. BUKA VS CODE — DEFAULT OWNER WORKFLOW

Default owner workflow sekarang adalah **satu VS Code lokal dengan root `C:\dev-vir`**, sehingga Explorer menampilkan semua repo dan owner bisa memakai Kilo + terminal Git + terminal VPS dalam satu layar.

Buka:

```powershell
code -n C:\dev-vir
```

Expected Explorer:

```text
dev-vir
├── bot-postx
├── media-bot
├── menfess
├── payment-bot
└── viralinmas-web
```

Saat memberi task ke Kilo/agent, selalu sebut repo exact, misalnya:

```text
REPO:
C:\dev-vir\media-bot
```

Tujuannya agar satu workspace multi-repo tidak membuat agent menulis repo yang salah.

Jika task besar membutuhkan isolasi context, owner masih boleh membuka repo pada window terpisah:

```powershell
code -n C:\dev-vir\payment-bot
```

Tetapi itu optional, bukan default.

---

# 7. TERMINAL VS CODE — LOCAL + VPS DALAM SATU WINDOW

Buka terminal VS Code:

```text
Ctrl + `
```

Buat beberapa terminal dengan tombol `+`.

Contoh layout:

```text
LOCAL WORK
→ Git / test / run bot / command lokal C:\dev-vir

VPS MASTER
→ shell SSH ke VPS

repo-specific terminal bila perlu
→ test / dependency repo tertentu
```

## 7.1 Login VPS dari terminal PowerShell lokal

Pastikan dulu:

```powershell
ssh -V
```

Lalu, hanya jika task memang membutuhkan VPS/runtime:

```powershell
ssh root@<VPS_IP>
```

Gunakan alamat VPS aktual dari baseline/task infrastructure terbaru. Jangan menulis password VPS ke source, docs, command history yang dibagikan, atau chat.

Setelah berhasil login, prompt terminal berubah menjadi shell Linux VPS, tetapi **VS Code tetap lokal** dan Explorer/Kilo tetap bekerja di `C:\dev-vir`.

Untuk keluar:

```bash
exit
```

## 7.2 Jangan pilih `Remote-SSH: Connect to Host` untuk workflow normal

VS Code **Remote-SSH** dipakai hanya jika owner memang sengaja ingin seluruh window VS Code bekerja pada filesystem remote VPS.

Kalau tujuan hanya:

```text
- Explorer repo lokal tetap terlihat
- Kilo tetap bekerja di repo lokal
- terminal Git lokal tetap ada
- satu terminal tambahan membuka VPS
```

maka **cukup gunakan `ssh root@<VPS_IP>` di terminal PowerShell lokal**.

Jika tidak sengaja masuk Remote-SSH dan pojok kiri bawah menunjukkan `SSH: ...`:

```text
Ctrl + Shift + P
→ Remote-SSH: Close Remote Connection
```

Kembali ke window lokal `C:\dev-vir`.

---

# 8. SETIAP MULAI KERJA — SYNC REPO DULU

Jalankan hanya pada repo yang akan dikerjakan.

Contoh Payment:

```powershell
Set-Location C:\dev-vir\payment-bot

git status --short
git branch --show-current
git log -1 --oneline
```

Jika working tree bersih dan branch memang siap disync:

```powershell
git pull --ff-only origin main
```

Jika `git status --short` menunjukkan file berubah/untracked penting, **jangan pull/reset/clean secara buta**. Lindungi WIP dulu.

Untuk audit semua repo cepat:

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
    Write-Host "`n--- $repo ---" -ForegroundColor Yellow
    git -C $path branch --show-current
    git -C $path log -1 --oneline
    git -C $path status --short
}
```

---

# 9. READY CHECK

Jalankan setelah fresh setup selesai.

```powershell
Write-Host "`n=== SOFTWARE ===" -ForegroundColor Cyan

$env:Path = [Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [Environment]::GetEnvironmentVariable("Path","User")

git --version
python --version
py --version
node --version
npm.cmd --version
code --version
winget --version

Write-Host "`n=== GIT IDENTITY ===" -ForegroundColor Cyan
Write-Host "Git name : $(git config --global --get user.name)"
Write-Host "Git email: $(git config --global --get user.email)"

if (Get-Command psql -ErrorAction SilentlyContinue) {
    psql --version
}
else {
    Write-Warning "psql belum tersedia pada PATH."
}

if (Get-Command ssh -ErrorAction SilentlyContinue) {
    ssh -V
}
elseif (Test-Path "C:\Program Files\Git\usr\bin\ssh.exe") {
    & "C:\Program Files\Git\usr\bin\ssh.exe" -V
    Write-Warning "SSH Windows belum ada di PATH; Git SSH tersedia sebagai fallback."
}
else {
    Write-Warning "ssh belum tersedia; ini OK jika sesi tidak membutuhkan VPS/SSH."
}

Write-Host "`n=== TELEGRAM DESKTOP ===" -ForegroundColor Cyan
winget list --id Telegram.TelegramDesktop -e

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

# 10. WEB LOCAL DATABASE — HANYA JIKA WEB AKAN DIJALANKAN

Fresh-PC setup hanya memasang PostgreSQL dan dependency. Setup tersebut **tidak**:

- membuat `.env` production;
- memasukkan secret;
- menjalankan migration production;
- mengambil production database.

Gunakan local/dev credential saja.

Contoh membuat database development:

```powershell
psql -U postgres -c "CREATE DATABASE viralinmas_dev;"
```

Konfigurasi development:

```text
C:\dev-vir\viralinmas-web\backend\.env
```

Gunakan variable dari `.env.example`. Jangan commit `.env` asli.

Setelah local `.env` siap:

```powershell
Set-Location C:\dev-vir\viralinmas-web\backend
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m scripts.seed_dev_owner
```

Jangan menjalankan migration production sebagai bagian fresh-PC setup.

---

# 11. RUN WEB LOCAL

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

```text
Frontend: http://localhost:3000
API:      http://127.0.0.1:8000
```

---

# 12. TEST / VALIDATION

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

Jangan memakai live Telegram, production payment, production DB, atau production migration sebagai test rutin jika mock/fake/staging/offline harness masih cukup.

---

# 13. GIT CHECKPOINT READ-ONLY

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

Jangan `git add .`.
Jangan reset/clean/discard WIP yang belum dipastikan aman.

---

# 14. VS CODE / AI WORKFLOW

Baseline:

```text
VS Code lokal: C:\dev-vir
  ├─ Explorer semua repo
  ├─ Kilo Code / executor
  ├─ terminal Git/test lokal
  └─ terminal SSH VPS jika dibutuhkan
```

9Router adalah model gateway, bukan source of truth project.

Runtime location, endpoint, tunnel, provider credential, dan deployed combo bersifat dinamis. Verifikasi lewat task VPS/infrastructure jika dibutuhkan.

Jangan menyimpan provider credential permanen di PC publik.
Jangan menduplikasi exact daftar model/provider/combo 9Router ke file ini.

---

# 15. SEBELUM PULANG DARI WARNET / LAPTOP PINJAMAN

## 15.1 Audit repo dulu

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

## 15.2 Cleanup lokal

Jalankan **hanya setelah pekerjaan penting aman di remote**.

```powershell
Remove-Item -Recurse -Force "C:\dev-vir" -ErrorAction SilentlyContinue

$gitCredentials = @(
    "LegacyGeneric:target=git:https://github.com",
    "LegacyGeneric:target=gh:github.com:viralinmas",
    "LegacyGeneric:target=git:https://faiqulhikam07@github.com"
)

foreach ($credential in $gitCredentials) {
    cmdkey /delete:$credential 2>$null
}

if ((git config --global --get user.name) -eq "faiqulhikam07") {
    git config --global --unset user.name
}

if ((git config --global --get user.email) -eq "92206585+faiqulhikam07@users.noreply.github.com") {
    git config --global --unset user.email
}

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
Test-Path "C:\dev-vir"

git config --global --get user.name
git config --global --get user.email

cmdkey /list |
Select-String -Pattern "github|faiqulhikam07|viralinmas" -CaseSensitive:$false
```

Jangan menghapus seluruh `.ssh`, browser profile, Credential Manager, atau data Windows lain secara membabi-buta karena dapat menjadi milik pemilik PC/laptop.

## 15.3 Logout manual

Logout akun owner yang benar-benar dipakai, misalnya:

```text
GitHub
ChatGPT / OpenAI
Google / Gmail
Telegram Desktop
VS Code / Settings Sync
Kilo/provider AI
Netlify
domain/VPS provider
payment gateway
layanan lain yang dibuka selama sesi
```

Jika login Telegram Desktop di warnet/laptop pinjaman, logout akun Telegram sebelum pulang dan jangan meninggalkan session aktif pada PC tersebut.

---

# 16. QUICK CHECKLIST

```text
FRESH PC
[ ] winget --version berhasil
[ ] Jika winget awalnya tidak dikenal, App Installer sudah dicek/register
[ ] Git tersedia
[ ] Git identity user.name + user.email owner sudah benar
[ ] VS Code tersedia
[ ] Python 3.12 tersedia
[ ] Node/npm tersedia
[ ] Telegram Desktop terpasang
[ ] PostgreSQL 18 tersedia bila Web akan dijalankan
[ ] psql PATH bekerja bila PostgreSQL dibutuhkan
[ ] ssh -V berhasil bila sesi membutuhkan VPS/SSH
[ ] Jika Windows OpenSSH gagal, Git SSH fallback sudah diverifikasi
[ ] Extension VS Code yang dibutuhkan terpasang

WORKSPACE
[ ] Semua 5 repo ada di C:\dev-vir
[ ] Tidak ada shared C:\dev-vir\.venv
[ ] Dependency tiap repo terpasang
[ ] VS Code lokal membuka C:\dev-vir
[ ] Kilo diberi exact repo path untuk tiap task

SETIAP MULAI KERJA
[ ] Git branch/HEAD/status dicek
[ ] Repo yang dikerjakan disync dengan aman
[ ] Current task/docs relevan dibaca

VPS — HANYA JIKA DIPERLUKAN
[ ] ssh -V berhasil
[ ] VPS dibuka lewat terminal lokal jika hanya butuh shell
[ ] Remote-SSH tidak dipakai kecuali memang ingin remote workspace
[ ] Tidak ada mutation production tanpa izin eksplisit

SEBELUM PULANG
[ ] Test sesuai task dijalankan
[ ] WIP penting aman di remote
[ ] Git identity owner dibersihkan dari PC publik bila diset global
[ ] Telegram Desktop sudah logout jika login
[ ] Tidak ada production secret tertinggal
[ ] Logout akun owner
[ ] Cleanup workspace/credential/session milik owner
```

---

# 17. SIGNATURE SAFETY

- Jangan expose/commit env asli, token, password, private key, cookie, Telegram session, DB dump, recovery material, atau data user.
- Jangan sentuh production DB, live Telegram/payment, VPS deploy/restart, migration production, atau destructive action tanpa izin owner eksplisit.
- SSH login hanya membuka akses shell; bukan izin mutation production.
- Jangan `git add .`; stage exact path.
- Jangan discard WIP yang belum aman.
- Owner adalah final authority.
- Bila authority, contract, atau data-safety ambigu: stop dan eskalasi ke owner.