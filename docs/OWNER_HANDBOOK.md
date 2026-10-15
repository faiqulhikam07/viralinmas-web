# VIRALINMAS — OWNER HANDBOOK

Satu panduan OWNER untuk **portfolio VIRALINMAS, fresh Windows/warnet/PC baru, workflow executor, Git, testing, dan security non-secret**.

Tujuan file ini: owner cukup mengikuti urutan dari atas tanpa harus mengingat setup dari percakapan lama.

Untuk aturan AI/provider/model gunakan `Project rules / live executor configuration`.
Untuk task aktif suatu repo, baca current-task canonical repo tersebut.


## MULAI DI SINI — PETA CEPAT (16 Oktober 2026)

Dokumen ini **panduan OWNER** (bahasa Indonesia, pembaca junior). Untuk agent, aturan ada di `AGENTS.md` masing-masing repo. GitHub adalah sumber resmi source dan task; Notion **diparkir**. WEB yang sedang dibangun adalah **WEB NEXT**; WEB lama tidak dihapus dan tetap menjadi referensi/rollback.

| Kebutuhan | Langsung ke bagian |
|---|---|
| Baru memakai PC Windows | [Bagian 2: instal tools](#2-fresh-windows--install-aplikasi-dasar) → [Bagian 3: VS Code](#3-vs-code-login--settings-sync--extension) |
| Repo belum diclone / repo baru | [Bagian 4: Git dan 7 repo](#4-git-identity--clone-full-7-repo) |
| Pasang dependency | [Bagian 5](#5-install-dependency-per-repo) — WEB NEXT punya instruksi tersendiri |
| Lanjut kerja di PC yang sama | [Bagian 8](#8-setiap-mulai-kerja--sync-repo-dulu) dan [Bagian 9](#9-ready-check) |
| Butuh SSH VPS | [Bagian 2.6](#26-ssh-untuk-vps--windows-openssh-atau-fallback-git-ssh); **Opsi A tetap utuh** |
| PC bersama/warnet | [Bagian 15](#15-sebelum-pulang-dari-warnet--laptop-pinjaman) |
| Detail VPS/DB/PM2 | `faiqulhikam07/viralinmas-ops/docs/OPERATIONS.md` (hasil audit terminal OWNER 2026-10-16) |

**Aturan membaca:** jalankan hanya bagian sesuai kebutuhan. Langkah yang masih bekerja jangan diganti demi gaya baru. Konfigurasi production, token, database asli dan backup tidak disimpan di PC publik.

**Peta repo:** `faiqulhikam07` memiliki 7 repository source utama; `viralinmas7` hanya runner cadangan. Nama repo akun kedua tidak menandakan produk atau source yang sama. WEB NEXT fokus implementasi Codex; GPT Chat dapat menjadi executor engineering repo lain.

**Backup:** belum dijadwalkan. Sementara backup production manual bila diminta, unduh arsip melalui SFTP; **tidak ada backup database staging** dan tidak menambah password ZIP. 9Router adalah **satu aplikasi**.

---

## DOKUMEN MANA YANG OWNER / AGENT BACA

**OWNER normalnya cukup membaca:**
- GitHub masing-masing repo untuk task dan status source; Notion diparkir untuk sekarang;
- file ini saat setup PC/warnet atau bingung workflow;
- README repo bila butuh orientasi singkat.

**GPT/Agent repo membaca:** `AGENTS.md` → `docs/START_HERE.md` → task/checklist/PRD yang relevan → source/tests. FEATURES/UX/ARCHITECTURE/OPERATIONS dibuka sesuai impact task, bukan semua docs sekaligus.

Setiap repo memakai `AGENTS.md` dan `docs/START_HERE.md` sebagai entry point portabel. GitHub adalah sumber utama; Notion belum digunakan dalam alur kerja aktif.

## WORKFLOW EKSEKUSI SAAT INI

Default Git mode = **AGENT-AUTO** karena workspace warnet/PC publik bisa restart/hilang.

```text
OWNER / Repo Chat
→ task + Product Area + acceptance + test contract
→ executor yang tersedia (lokal/cloud)
→ task branch + push checkpoint bila substantive / PC tidak stabil
→ executor menjalankan required tests jika mampu
→ bila tidak mampu: runner lain
→ bila masih tidak mampu / runtime-specific: VPS STAGING exact SHA
→ PASS
→ agent commit/merge/push main
→ Repo Chat audit GitHub dan memperbarui dokumen repo terkait
```

Jika OWNER berkata `git manual` / `saya cek dulu`, override ke **OWNER-MANUAL** untuk task itu.

Prompt task harus **executor-neutral**. Nama Kilo/Work/Codex/Copilot/Claude/Antigravity hanya routing; kontrak task tetap REPO/TASK/SCOPE/ACCEPTANCE/TEST CONTRACT/GIT MODE/BOUNDARIES.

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
5. Login VS Code + aktifkan Settings Sync
   - pakai profile owner/VIRALINMAS yang biasa dipakai
   - tunggu settings/profile/extensions tersinkron
   - install extension manual hanya sebagai fallback
6. Set/verifikasi Git identity owner + clone repo
7. Install dependency per repo
8. Buka C:\dev-vir di VS Code lokal
9. Ready check
↓
SETIAP MULAI KERJA
10. Sync repo yang akan dikerjakan
11. Jalankan test sesuai task
12. Coding dengan executor lokal/cloud yang dipilih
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
- VS Code Settings Sync dapat memulihkan profile/settings/extensions, sehingga fresh PC tidak perlu selalu install extension satu per satu.
- SSH tidak wajib untuk coding lokal. Siapkan saat owner memang perlu akses VPS.
- Normal workflow PC owner/warnet adalah **VS Code lokal + executor lokal + terminal lokal**. Terminal SSH VPS hanya dibuka bila task memang butuh VPS.
- **Executor cloud via browser** (mis. Codex Cloud/Work bila tersedia) dapat coding + compile/lint/build/tests dari HP/Chrome. GitHub tetap source of truth dan GitHub Actions bukan runner wajib.
- Jangan memakai VS Code Remote-SSH untuk workflow normal hanya karena ingin membuka shell VPS.

---

# 1. RULES PALING PENTING

- Root workspace: `C:\dev-vir`.
- Repo aktif pada akun utama: **7 repo**.
- `C:\dev-vir` hanya container folder. **Jangan `git init` di root ini.**
- Setiap repo Python memakai `.venv` sendiri.
- Jangan membuat shared `C:\dev-vir\.venv`.
- Jangan install dependency project dengan global `pip`.
- Jangan copy/simpan `.env` production, DB dump production, SSH private key, token, API key, Telegram session, cookie, recovery material, atau credential production ke PC publik.
- Jangan menjalankan production migration, deploy, live Telegram/payment, restart service production, atau destructive action tanpa instruksi owner eksplisit.
- Jangan `git add .`; stage exact path.
- Production VPS baru berada di `/srv/viralinmas/production/`; `/root/viralinmas/` adalah referensi VPS lama. SSH login bukan izin untuk mengubah production.

---

## 1.1 Requirement ringkas per workspace

Baseline owner untuk coding lokal / warnet:

| Tool / runtime | Wajib untuk | Catatan |
|---|---|---|
| Git | Semua repo | Clone, sync, commit, push; GitHub tetap source of truth. |
| Python 3.12 | PAYMENT, MEDIA, MENFESS, OPS, backend WEB | Gunakan `.venv` per repo; jangan shared/global pip. |
| Node.js LTS + npm | frontend WEB | Fresh clone memakai `npm ci` karena ada lockfile. |
| PostgreSQL client/server lokal | WEB bila task butuh DB/Alembic/integration | Gunakan credential DEV lokal; jangan reuse production. |
| VS Code | Workflow lokal owner/Kilo | Optional bila hanya memakai Codex Cloud lewat browser. |
| Chrome/modern browser | ChatGPT/Codex Cloud | Codex Cloud dapat dipakai via web; ChatGPT/Codex desktop tidak wajib. |
| SSH client | Hanya task VPS | Tidak diperlukan untuk coding/test lokal atau Codex Cloud. |

Current OPS source memakai **Python 3.12 standard library only**. Belum ada `requirements.txt` atau `pyproject.toml` third-party yang canonical di repo OPS; jangan mengarang dependency sampai source resmi menambahkannya.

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

VS Code Settings Sync dapat menyinkronkan **setting terminal/profile VS Code**, tetapi tidak memasang SSH client pada Windows dan tidak membawa credential SSH. Jadi bagian SSH di bawah tetap diverifikasi per-PC.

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

### Yang tidak ikut Settings Sync

Anggap item berikut **per-PC**, bukan bagian dari profile VS Code:

```text
ssh.exe / Windows OpenSSH Capability
PATH Windows
%USERPROFILE%\.ssh\config
%USERPROFILE%\.ssh\known_hosts
SSH private key
password VPS
credential/session SSH lain
```

Jangan mencoba memasukkan private key/password ke Settings Sync.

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

# 3. VS CODE LOGIN + SETTINGS SYNC + EXTENSION

Jalankan setelah `code --version` berhasil.

## 3.1 Dua login GitHub di VS Code — beda fungsi

Pada fresh PC, VS Code dapat terlihat meminta login GitHub pada dua konteks yang berbeda. Keduanya boleh memakai akun GitHub owner yang sama.

```text
GitHub account / authentication
→ dipakai fitur atau extension yang membutuhkan akses GitHub
→ contoh: GitHub integration / Copilot sesuai extension yang digunakan

VS Code Settings Sync
→ dipakai untuk membawa konfigurasi VS Code antar-PC
→ settings, profile, extensions, keybindings, snippets, dan state VS Code yang didukung
```

Jadi dua permintaan login tersebut **bukan berarti harus mempunyai dua akun GitHub berbeda**.

Pada warnet/laptop pinjaman, logout keduanya sebelum pulang jika keduanya digunakan.

## 3.2 Settings Sync adalah jalur utama

Pada fresh PC:

1. buka VS Code;
2. login account owner yang biasa dipakai;
3. aktifkan **Settings Sync**;
4. pilih profile owner/VIRALINMAS yang biasa dipakai bila tersedia;
5. tunggu extension/settings selesai dipulihkan;
6. baru cek extension yang masih kurang.

Cek extension:

```powershell
code --list-extensions
```

Extension yang biasanya dibutuhkan VIRALINMAS antara lain:

```text
ms-python.python
ms-python.vscode-pylance
dbaeumer.vscode-eslint
esbenp.prettier-vscode
kilocode.Kilo-Code
GitHub.copilot
GitHub.copilot-chat
```

Copilot bersifat optional jika owner sedang tidak memakainya.
Tidak perlu extension Tailwind khusus VIRALINMAS Web karena frontend saat ini tidak memakai Tailwind.

## 3.3 Install manual hanya fallback

Jika Settings Sync tidak aktif, belum selesai, atau ada extension yang tidak ikut terpasang, jalankan hanya extension yang memang kurang:

```powershell
code --install-extension ms-python.python --force
code --install-extension ms-python.vscode-pylance --force

code --install-extension dbaeumer.vscode-eslint --force
code --install-extension esbenp.prettier-vscode --force

code --install-extension kilocode.Kilo-Code --force

code --install-extension GitHub.copilot --force
code --install-extension GitHub.copilot-chat --force
```

Jangan reinstall semua extension secara buta jika Settings Sync sudah memulihkannya.

## 3.4 Terminal profile yang boleh ikut sync

Setting terminal VS Code dapat disimpan pada profile/settings owner, misalnya default integrated terminal menggunakan PowerShell. Setting seperti ini dapat ikut Settings Sync karena merupakan konfigurasi VS Code.

Contoh setting yang aman untuk disinkronkan:

```json
{
  "terminal.integrated.defaultProfile.windows": "PowerShell"
}
```

Jika owner membuat `terminal.integrated.profiles.windows`, pastikan isinya hanya konfigurasi executable/profile yang aman dan memang tersedia di banyak PC.

Yang penting:

```text
VS Code terminal/profile setting  → boleh ikut Settings Sync
ssh.exe / PATH Windows             → setup per-PC
.ssh/config + known_hosts          → file user Windows, bukan Settings Sync
SSH private key / password         → jangan sync
```

Normal VIRALINMAS tetap memakai **VS Code lokal**. Untuk membuka VPS cukup jalankan `ssh ...` pada terminal lokal ketika task memang membutuhkan VPS; tidak perlu menjadikan Remote-SSH sebagai default.

## 3.5 Data yang tidak boleh masuk Settings Sync

Settings Sync **bukan** tempat menyimpan:

```text
.env asli
token / API key
password
SSH private key
Telegram session
cookie/session login
recovery code/material
production credential
```

---

# 4. GIT IDENTITY + CLONE FULL 7 REPO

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

## 4.2 Clone full 7 repo

Buat workspace:

```powershell
New-Item -ItemType Directory -Force C:\dev-vir
Set-Location C:\dev-vir
```

Clone repo yang **belum ada** dalam satu blok PowerShell. Repo lama yang sudah ada **tidak ditimpa atau di-pull otomatis**; remote diperiksa agar tidak salah akun.

```powershell
& {
    $ErrorActionPreference = 'Stop'
    $root = 'C:\dev-vir'
    New-Item -ItemType Directory -Force -Path $root | Out-Null
    $repos = @(
        @{ name='viralinmas-web-next'; upstream='viralinmas-web-next' },
        @{ name='viralinmas-web'; upstream='viralinmas-web' },
        @{ name='payment-bot'; upstream='payment-bot' },
        @{ name='media-bot'; upstream='media-bot' },
        @{ name='menfess'; upstream='menfess-bot' },
        @{ name='autopost-bot'; upstream='autopost-bot' },
        @{ name='viralinmas-ops'; upstream='viralinmas-ops' }
    )
    foreach ($repo in $repos) {
        $path = Join-Path $root $repo.name
        $url = 'https://github.com/faiqulhikam07/' + $repo.upstream + '.git'
        if (Test-Path (Join-Path $path '.git')) {
            $remote = (git -C $path remote get-url origin 2>$null)
            if ($LASTEXITCODE -ne 0 -or ($remote -notlike ('*faiqulhikam07/' + $repo.upstream + '*'))) {
                throw "REMOTE MISMATCH: $path -> $remote"
            }
            Write-Host "SUDAH ADA: $path (tidak diubah)"
        } elseif (Test-Path $path) {
            throw "FOLDER EXIST TANPA GIT: $path — periksa manual, jangan ditimpa"
        } else {
            git clone $url $path
            if ($LASTEXITCODE -ne 0) { throw "CLONE GAGAL: $url" }
            Write-Host "CLONE PASS: $path"
        }
    }
    Write-Host 'SELESAI: 7 repo diperiksa'
}
```

Clone private repo dapat meminta login GitHub pada clone pertama.

Hasil:

```text
C:\dev-vir
├── viralinmas-web-next
├── viralinmas-web
├── payment-bot
├── media-bot
├── menfess
├── autopost-bot
└── viralinmas-ops
```

| Domain | Local path | Remote |
|---|---|---|
| WEB NEXT (pengembangan utama) | `C:\dev-vir\viralinmas-web-next` | `https://github.com/faiqulhikam07/viralinmas-web-next.git` |
| WEB LEGACY (referensi/berjalan) | `C:\dev-vir\viralinmas-web` | `https://github.com/faiqulhikam07/viralinmas-web.git` |
| PAYMENT | `C:\dev-vir\payment-bot` | `https://github.com/faiqulhikam07/payment-bot.git` |
| MEDIA | `C:\dev-vir\media-bot` | `https://github.com/faiqulhikam07/media-bot.git` |
| MENFESS | `C:\dev-vir\menfess` | `https://github.com/faiqulhikam07/menfess-bot.git` |
| AUTOPOST | `C:\dev-vir\autopost-bot` | `https://github.com/faiqulhikam07/autopost-bot.git` |
| OPS | `C:\dev-vir\viralinmas-ops` | `https://github.com/faiqulhikam07/viralinmas-ops.git` |

Jangan jalankan:

```powershell
git init C:\dev-vir
```

---

# 5. INSTALL DEPENDENCY PER REPO

Dependency dipasang **per repo**, bukan global. Jalankan hanya untuk repo yang ingin dikerjakan.

## 5.0 WEB NEXT — Backend dan Frontend (Windows PowerShell)

**WEB NEXT adalah prioritas pengembangan WEB.** Source menetapkan Python 3.12 dan Node.js 22. Manifest yang dicek: `backend/requirements-dev.txt` (mengimpor `requirements.txt`: FastAPI, Uvicorn, Psycopg; tambahan HTTPX) serta `frontend/package.json`/`package-lock.json` (Next.js 15, React 19, TypeScript). Jangan memakai dependency lama WEB untuk WEB NEXT.

Bila repo sudah diclone, jalankan satu blok ini dari PowerShell lokal, bukan VPS:

```powershell
& {
    $ErrorActionPreference = 'Stop'
    $repo = 'C:\dev-vir\viralinmas-web-next'
    if (-not (Test-Path (Join-Path $repo '.git'))) { throw 'WEB NEXT belum diclone; jalankan Bagian 4 dulu' }
    Set-Location $repo
    if (-not (Test-Path '.venv\Scripts\python.exe')) {
        py -3.12 -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 venv gagal' }
    }
    & '.\.venv\Scripts\python.exe' -m pip install -r backend/requirements-dev.txt
    if ($LASTEXITCODE -ne 0) { throw 'WEB NEXT backend dependency gagal' }
    Push-Location frontend
    try {
        npm.cmd ci
        if ($LASTEXITCODE -ne 0) { throw 'WEB NEXT frontend dependency gagal' }
        npm.cmd run typecheck
        if ($LASTEXITCODE -ne 0) { throw 'WEB NEXT typecheck gagal' }
    } finally { Pop-Location }
    Write-Host 'WEB NEXT LOCAL DEPENDENCY + TYPECHECK: PASS'
}
```

Pengujian penuh WEB NEXT sudah tersedia di `scripts/check_all_local.sh` untuk Bash. Jangan menjalankan file `.sh` langsung sebagai command PowerShell; gunakan Bash/WSL bila tersedia. Tidak wajib menjalankan test seluruh 7 repo setiap kali membuka PC.

---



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

## 5.6 BOT-AUTOPOST

`autopost-bot` memakai `pyproject.toml` sebagai dependency utama.

```powershell
Set-Location C:\dev-vir\autopost-bot
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pip check
```

---


## 5.7 OPS

Current OPS implementation memakai **Python 3.12 standard library only** dan saat ini **tidak memiliki third-party dependency manifest** (`requirements.txt` / `pyproject.toml` belum canonical).

Untuk workspace lokal yang konsisten, boleh tetap buat `.venv`:

```powershell
Set-Location C:\dev-vir\viralinmas-ops
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
.\.venv\Scripts\python.exe -m compileall -q ops tests
```

Tidak ada `pip install -r requirements.txt` untuk OPS saat ini. Bila runtime Telegram/Agent/provider nanti menambah package third-party, ikuti manifest canonical repo OPS yang dibuat oleh task resmi; jangan install package berdasarkan asumsi.

Current offline verification baseline:
- Python 3.12;
- `unittest` standard library;
- `compileall`;
- tidak membutuhkan Telegram token, TOTP seed, VPS credential, provider AI, atau production secret untuk test offline.


# 6. BUKA VS CODE — DEFAULT OWNER WORKFLOW

Default owner workflow sekarang adalah **satu VS Code lokal dengan root `C:\dev-vir`**, sehingga Explorer menampilkan semua repo dan owner bisa memakai Kilo + terminal Git + terminal VPS dalam satu layar.

Buka:

```powershell
code -n C:\dev-vir
```

Expected Explorer:

```text
dev-vir
├── autopost-bot
├── media-bot
├── menfess
├── payment-bot
├── viralinmas-ops
└── viralinmas-web
```

Saat memberi task ke executor, selalu sebut repo exact, misalnya:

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

Jika profile/settings VS Code owner sudah tersinkron, default terminal dan preference integrated terminal dapat ikut kembali. Tetapi command `ssh` tetap hanya akan bekerja bila SSH client/PATH pada PC tersebut sudah tersedia.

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
    "viralinmas-web-next",
    "viralinmas-web",
    "payment-bot",
    "media-bot",
    "menfess",
    "autopost-bot",
    "viralinmas-ops"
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
    "autopost-bot",
    "viralinmas-ops"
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
    "C:\dev-vir\viralinmas-web-next\.venv\Scripts\python.exe",
    "C:\dev-vir\viralinmas-web\backend\.venv\Scripts\python.exe",
    "C:\dev-vir\payment-bot\.venv\Scripts\python.exe",
    "C:\dev-vir\media-bot\.venv\Scripts\python.exe",
    "C:\dev-vir\menfess\.venv\Scripts\python.exe",
    "C:\dev-vir\autopost-bot\.venv\Scripts\python.exe",
    "C:\dev-vir\viralinmas-ops\.venv\Scripts\python.exe"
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

Jika Settings Sync sudah selesai tetapi extension yang diharapkan tidak muncul pada check di atas, install hanya extension yang kurang memakai fallback pada bagian 3.3.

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

## AUTOPOST

```powershell
Set-Location C:\dev-vir\autopost-bot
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
    "C:\dev-vir\autopost-bot"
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

# 14. EXECUTOR / AI WORKFLOW

Baseline saat ada PC/warnet:

```text
VS Code lokal: C:\dev-vir
  ├─ Explorer semua repo
  ├─ executor lokal yang tersedia
  ├─ terminal Git/test lokal
  └─ terminal SSH VPS hanya jika task membutuhkan
```

Saat HP-only, gunakan executor cloud yang tersedia. Repo Chat tetap menentukan task dan test contract. Jangan membuat prompt berbeda hanya karena executor berbeda; prompt tetap executor-neutral.

**Runner ladder:** executor yang mengerjakan → runner lain bila perlu → VPS STAGING exact candidate SHA hanya bila masih perlu/runtime-specific.

Profile/settings/extensions VS Code owner boleh dipulihkan lewat Settings Sync. SSH client, PATH OS, `.ssh` files, private key, password, dan credential tetap state per-PC dan tidak boleh dianggap ikut sync.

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
    "autopost-bot",
    "viralinmas-ops"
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
GitHub authentication di VS Code / extension yang dipakai
VS Code Settings Sync
GitHub di browser / Git Credential Manager bila login dibuat selama sesi
ChatGPT / OpenAI
Google / Gmail
Telegram Desktop
Kilo/provider AI
Netlify
domain/VPS provider
payment gateway
layanan lain yang dibuka selama sesi
```

Jika login Telegram Desktop di warnet/laptop pinjaman, logout akun Telegram sebelum pulang dan jangan meninggalkan session aktif pada PC tersebut.

Jika Settings Sync dipakai di PC publik, pastikan akun owner benar-benar sign out dari VS Code sebelum meninggalkan PC. Logout Settings Sync tidak otomatis berarti seluruh login GitHub lain pada browser/extension sudah logout; cek konteks login yang benar-benar dipakai selama sesi.

---

# 16. QUICK CHECKLIST

```text
FRESH PC
[ ] winget --version berhasil
[ ] Jika winget awalnya tidak dikenal, App Installer sudah dicek/register
[ ] Git tersedia
[ ] Git identity user.name + user.email owner sudah benar
[ ] VS Code tersedia
[ ] Login VS Code / Settings Sync owner berhasil bila profile akan dipulihkan
[ ] Profile/settings/extensions selesai tersinkron
[ ] Extension manual hanya dipasang jika masih kurang setelah sync
[ ] Python 3.12 tersedia
[ ] Node/npm tersedia
[ ] Telegram Desktop terpasang
[ ] PostgreSQL 18 tersedia bila Web akan dijalankan
[ ] psql PATH bekerja bila PostgreSQL dibutuhkan
[ ] ssh -V berhasil bila sesi membutuhkan VPS/SSH
[ ] Jika Windows OpenSSH gagal, Git SSH fallback sudah diverifikasi
[ ] SSH executable/PATH diverifikasi per-PC; jangan diasumsikan ikut Settings Sync

WORKSPACE
[ ] Semua 6 repo ada di C:\dev-vir
[ ] Tidak ada shared C:\dev-vir\.venv
[ ] Dependency tiap repo terpasang
[ ] VS Code lokal membuka C:\dev-vir
[ ] Executor diberi exact repo/path + task scope

SETIAP MULAI KERJA
[ ] Git branch/HEAD/status dicek
[ ] Repo yang dikerjakan disync dengan aman
[ ] Current task/docs relevan dibaca

VPS — HANYA JIKA DIPERLUKAN
[ ] ssh -V berhasil
[ ] VPS dibuka lewat terminal lokal jika hanya butuh shell
[ ] Remote-SSH tidak dipakai kecuali memang ingin remote workspace
[ ] `.ssh` config/known_hosts/key diperlakukan sebagai state per-PC, bukan Settings Sync
[ ] Tidak ada mutation production tanpa izin eksplisit

SEBELUM PULANG
[ ] Test sesuai task dijalankan
[ ] WIP penting aman di remote
[ ] Git identity owner dibersihkan dari PC publik bila diset global
[ ] Telegram Desktop sudah logout jika login
[ ] VS Code Settings Sync / GitHub authentication yang dipakai sudah logout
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

---

## 18. SECURITY & RECOVERY

### 18.1 Data boundary

- `VIRALINMAS`: non-secret workspace/GPT artifacts as needed.
- `VIRALINMAS_OWNER`: owner-private recovery, encrypted backups, account and
  asset inventory, VPS notes, and credential-location references.
- GitHub: reviewed source and non-secret documentation.
- VPS: production runtime and data, not a backup.
- Local workspace: development and WIP, not a long-term backup.


### 18.2 3-2-1 backup policy

Maintain:

- three recoverable copies of business-critical assets;
- two different storage/account boundaries;
- one offline or independently controlled encrypted copy.

Recommended categories:

- encrypted PostgreSQL logical dumps;
- encrypted VPS configuration/environment backup;
- periodic verified Git bundles for critical private repos;
- owner/recovery manual;
- private account and Telegram asset map;
- unique legacy archive that cannot be reproduced.

Do not upload plaintext env files, tokens, keys, database dumps, recovery codes,
or private identity maps.

### 18.3 Source backup

Day-to-day source continuity:

```text
reviewed work
-> AGENT-AUTO commit/push (atau OWNER-MANUAL bila dipilih)
-> private GitHub canonical repository
```

Use encrypted Git bundles periodically and before major rename, migration,
release, or archive cleanup. Verify a bundle before relying on it.

### 18.4 Database backup

- Use PostgreSQL logical dumps for production portability.
- Keep dumps outside source repositories.
- Encrypt before off-server storage.
- Maintain retention appropriate to daily/weekly/monthly recovery needs.
- Test restore on an isolated disposable database.
- A backup file that has never passed restore validation is not sufficient
  recovery evidence.

### 18.5 Production change gate

Before risky deploy, migration, or rename:

1. Record current commit/process/path without exposing secret values.
2. Create and verify a database backup.
3. Back up relevant restricted config.
4. Confirm rollback/recovery steps.
5. Obtain exact owner approval.
6. Run preflight.
7. Verify production from live evidence after the change.

### 18.6 Account and Telegram resilience

- Separate daily operations, backup storage, and recovery authority.
- Keep strong multi-factor recovery outside the account it protects.
- Bot platform ownership, application owner/admin IDs, and channel/group
  ownership are different boundaries.
- Application roles come from environment/config and should support multiple
  owner/admin IDs where the product requires failover.
- Do not replace a bot, change its username, or revoke its token solely because
  an operator account is temporarily inaccessible.
- Private handles, numeric IDs, tokens, invite links, and recovery details must
  not be written in project docs.

### 18.7 Shared/public PC policy

Treat a warnet or borrowed device as untrusted.

Do not bring:

- production env or database;
- SSH private/root credential;
- password vault containing all accounts;
- Telegram session/token;
- provider credential;
- backup codes or private recovery archive.

Use minimum-scope accounts. Prefer an approved restricted SSH tunnel to the
9Router VPS gateway instead of installing provider credentials locally.
Restricted tunnel access remains a separately verified infrastructure task.

Before leaving:

1. Ensure important WIP is reviewed and stored in GitHub.
2. Sign out GitHub, VS Code sync, ChatGPT, and browser profiles.
3. Remove cloned repos, local env, tunnel config, and temporary exports.
4. Remove stored credentials from browser/credential manager.
5. Revoke or rotate credentials that were actually exposed.

### 18.8 Incident response

If a secret or recovery asset is exposed:

1. Stop using it.
2. Revoke/rotate through the authoritative provider.
3. Search Git history, logs, issues, screenshots, and backups for copies.
4. Remove exposure using a reviewed process.
5. Review unauthorized activity.
6. Record non-secret incident outcome and follow-up.

### 18.9 Periodic owner checklist

- Canonical repos reachable and important WIP checkpointed.
- Production database backup exists and latest restore test is known.
- Encrypted owner-private backup is current.
- Offline recovery copy is current.
- No plaintext secrets in Git, Drive workspace docs, or chat.
- VPS/config/process inventory is current.
- Account recovery material is independently available.
- Legacy sensitive archive retention has been reviewed.

Exact account names, credential locations, backup filenames, and recovery
procedures remain in `VIRALINMAS_OWNER`, not in this repository.

---

## 19. TERMINAL COMMAND STANDARD

Selalu sebut target terminal sebelum command:

```text
LOCAL WORK
→ Windows PowerShell / VS Code terminal lokal

VPS
→ shell Linux VPS; OWNER yang menjalankan
```

- Jangan campur PowerShell dan Bash tanpa label jelas.
- Multi-line PowerShell yang harus one-paste: gunakan `& { ... }`.
- Multi-line Linux/VPS: gunakan satu fenced `bash` block; untuk operasi penting gunakan wrapper fail-fast sesuai Project VPS baseline.
- Command interaktif seperti login/password prompt boleh terpisah bila wrapper justru membingungkan.
- Jangan pernah menaruh password/token/private key/secret di command block.
- Repo identity wajib jelas: `REPO`, GitHub repo, local path atau VPS environment/path bila relevan.
- Production command tetap kecil, checkpointed, dan membutuhkan izin OWNER eksplisit; one-paste bukan alasan membuat mega-mutation.

