# VIRALINMAS — START HERE

Panduan praktis owner untuk PC baru / warnet / laptop teman / fresh install:
software, setup, jalankan project, test, dan pindah PC dengan aman.

Untuk aturan kerja AI, baca [AI_OPERATING_RULES.md](AI_OPERATING_RULES.md).
Untuk status task aktif, baca [`docs/CURRENT_TASK.md`](../CURRENT_TASK.md).

---

## QUICK START — BOT PYTHON (Paling Mudah)

Arahkan owner yang fokus kerja pada Media/Payment/Menfess (bukan Web) ke jalur ini.
Mudah: install aplikasi minimal, buat venv per repo, jalankan bot.

> **Lokasi root:** `C:\dev-vir`
> **Masing-masing repo punya .venv sendiri.** Jangan ada shared/global venv di C:\dev-vir.

Jalur paling mudah untuk bot Python:

```powershell
mkdir C:\dev-vir -Force
cd C:\dev-vir
# Clone salah satu repo bot:
#   payment-bot:  C:\dev-vir\payment-bot
#   media-bot:    C:\dev-vir\media-bot
#   menfess:      C:\dev-vir\menfess
git clone https://github.com/faiqulhikam07/<nama-repo>.git
cd <nama-repo>
# Buat venv per repo
python -m venv .venv
# Aktifkan PowerShell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
# Install dependency
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

> **PAYMENT** berjalan di `C:\dev-vir\payment-bot` dengan `.venv` sendiri.
> **MEDIA** berjalan di `C:\dev-vir\media-bot` dengan `.venv` sendiri.
> **MENFESS** berjalan di `C:\dev-vir\menfess` dengan `.venv` sendiri.
> **TIDAK** ada `python -m venv` di `C:\dev-vir` root.
> **TIDAK** ada `pip install` global di C:\dev-vir.

---

## BLOK A — INSTALL APLIKASI

Instal aplikasi wajib untuk semua owner:

```powershell
# Git via winget
winget install --id Git.Git -e

# Visual Studio Code via winget
winget install --id Microsoft.VisualStudioCode -e

# Python 3.12 via winget (verify package before use)
winget install --id Python.Python.3.12 -e

# ChatGPT Windows client — verify command/package valid sebelum dokumentasikan
# Jika tidak bisa diverifikasi, catat sebagai "manual install dari openai.com"
```

> **Gunakan winget bila tersedia.** Jika tidak, unduh installer resmi dari situs masing-masing.
> **Untuk ChatGPT Windows, verifikasi command/package yang valid sebelum mendokumentasikan.**
> **Jangan menebak package ID jika tidak bisa diverifikasi.**

---

## BLOK B — VERIFY INSTALL

Command untuk verify instalasi:

```powershell
git --version
python --version
# Expected: 3.12.x
code --version
```

> **Expected Python: 3.12.x.**

---

## BLOK C — VS CODE EXTENSIONS

Dokumentasikan command install untuk kebutuhan bot minimal:

```powershell
# Python extension
code --install-extension ms-python.python

# Pylance
code --install-extension ms-python.pylance

# Kilo Code
code --install-extension kilocode.Kilo-Code
```

> **Exact extension IDs yang benar:** `ms-python.python`, `ms-python.pylance`, `kilocode.Kilo-Code`.
>
> **VS Code Settings Sync boleh digunakan** untuk extensions/settings,
> **tetapi TIDAK menyimpan .env, token, API key, password, SSH key, Telegram session, atau credential lain.**
> Semua secret dikonfigurasi manual per PC.

---

## BLOK D — WORKSPACE ROOT

```powershell
mkdir C:\dev-vir -Force
cd C:\dev-vir
```

> **Tegaskan:**
> - ini hanya container folder
> - jangan `python -m venv` di sini
> - jangan `pip install` di sini
> - jangan `git init` di sini

---

## BLOK E — CLONE SATU REPO

Masing-masing repo canonical mapping:

```powershell
# WEB
mkdir C:\dev-vir -Force
cd C:\dev-vir
git clone https://github.com/faiqulhikam07/viralinmas-web.git
cd viralinmas-web

# PAYMENT
mkdir C:\dev-vir -Force
cd C:\dev-vir
git clone https://github.com/faiqulhikam07/payment-bot.git
cd payment-bot

# MEDIA
mkdir C:\dev-vir -Force
cd C:\dev-vir
git clone https://github.com/faiqulhikam07/media-bot.git
cd media-bot

# MENFESS
mkdir C:\dev-vir -Force
cd C:\dev-vir
git clone https://github.com/faiqulhikam07/menfess-bot.git
cd menfess
```

> **Berikan masing-masing command clone terpisah** supaya owner tinggal pilih SATU.
> **Di PC publik/warnet tetap rekomendasikan clone hanya repo yang sedang dikerjakan.**

---

## BLOK F — PYTHON VENV PER REPO

Contoh canonical menggunakan Media:

```powershell
cd C:\dev-vir\media-bot
python -m venv .venv

# Aktifkan PowerShell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

> **Tegaskan bahwa Payment dan Menfess membuat .venv masing-masing di root repo mereka sendiri.**
> Setiap repo memiliki venv sendiri, tidak ada shared venv di C:\dev-vir.

---

## BLOK G — DEPENDENCY PER REPO

Setelah .venv aktif:

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip check
```

> **Tegaskan:** requirements.txt milik masing-masing repo adalah source dependency repo tersebut.
> **JANGAN** membuat shared/global bot venv di C:\dev-vir.

---

## BLOK H — VS CODE INTERPRETER

Dokumentasikan:

```
Ctrl+Shift+P
Python: Select Interpreter
.\.venv\Scripts\python.exe
```

---

## BLOK I — READY CHECK

Command:

```powershell
python --version
python -m pip check
git status --short
git branch --show-current
git log --oneline -5
```

> **Jika pytest tersedia:**
> python -m pytest -q

> **Jangan jadikan live Telegram/production credential sebagai test setup rutin.**

---

## BLOK J — OPEN VS CODE

```powershell
code .
```

> **Workflow:**
> VS Code → Kilo Code → Open in Tab / Agent Manager bila tersedia → 9Router bila dibutuhkan → mulai task

---

## QUICK START — WEB (Tetap Terpisah)

> **Web membutuhkan stack tambahan:** Python, Node/npm, PostgreSQL.
> **Jangan campurkan kebutuhan Web ke jalur BOT PYTHON** sehingga owner tidak perlu install Node/PostgreSQL hanya untuk bekerja pada Media/Payment/Menfess.

Setup lengkap Web:

```powershell
# 1. Clone web repo
cd C:\dev-vir
git clone https://github.com/faiqulhikam07/viralinmas-web.git
cd viralinmas-web

# 2. Setup backend
cd backend
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# 3. Setup PostgreSQL (development)
# Pastikan service jalan di port 5432
# Buat database: viralinmas_dev
# Isi variable di backend/.env dari .env.example (jangan commit .env asli)

# 4. Migration + seed
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m scripts.seed_dev_owner

# 5. Run
# Terminal 1: uvicorn di backend
# Terminal 2: npm.run dev di frontend
```

---

## BLOK K — 9Router — verify runtime first

9Router adalah model gateway, bukan agent dan bukan source of truth. Exact provider/model combo canonical hanya berada di AI_OPERATING_RULES.md; jangan menyalinnya ke tutorial ini.

> **Runtime location, health, version, endpoint/tunnel, dan current deployed config bersifat dynamic dan UNVERIFIED** pada docs-only checkpoint ini. Verifikasi melalui task infrastructure yang disetujui sebelum digunakan. Jangan simpan provider credential di PC publik. `C:\dev-vir\RUN-9ROUTER.cmd` hanya local fallback/historical helper.

---

## BLOK L — WARNET SECURITY (Kuat)

- jangan simpan production .env
- jangan simpan SSH private key
- jangan simpan DB dump
- jangan simpan Telegram session
- jangan simpan PAT/provider credential permanen
- logout GitHub
- logout Google/Drive
- logout ChatGPT
- logout VS Code/Kilo/provider bila relevan
- hapus repo lokal setelah pekerjaan sudah aman di remote
- bersihkan credential/browser sebelum pulang

---

## BLOK M — SEBELUM PULANG dari warnet

```powershell
cd C:\dev-vir\viralinmas-web
git status --short
git log --oneline -5
```

Lalu:

1. Sign out GitHub, VS Code, ChatGPT, browser profile.
2. Hapus `.env` lokal, folder project (setelah source aman di remote), tunnel config, dan temporary export yang dibuat di PC itu.
3. Hapus stored credentials dari credential manager/browser.
4. Jangan tinggalkan SSH key, root credential, token, dump, atau recovery code.
5. Revoke/rotate credential yang benar-benar terekspos.

---

## BLOK N — CHECKLIST CEPAT

```text
[ ] Git, VS Code, Python 3.12 tersedia (sesuai repo)
[ ] Satu repo dipilih dan diclone
[ ] BLOK A s.d. BLOK J sudah dibaca
[ ] AGENTS.md + docs/CURRENT_TASK.md dibaca
[ ] git status/branch/HEAD/remote dicek (read-only)
[ ] Dependency + .env lokal siap (tanpa production secret)
[ ] Venv aktif di repo yang dikerjakan
[ ] Interpreter VS Code terpilih ke .venv
[ ] Ready check passing (Block I)
[ ] Logout + cleanup publik selesai sebelum pulang
```

---

## BLOK O — AI OPERATING RULES REFERENCE

> **AI_OPERATING_RULES.md tetap source untuk konfigurasi AI/provider yang volatile.**
> Jangan menambahkan exact daftar model/provider 9Router ke START_HERE.
> Keputusan owner terbaru yang eksplisit adalah sumber kebenarannya.

---

## BLOK P — SIGNATURE SAFETY

> **Hard safety rules:** jangan expose/commit env asli, token, password, key, cookie, Telegram session, dump database, recovery data, atau data user.
> **Jangan sentuh production DB, live Telegram/payment, VPS, migration, deploy, atau destructive action** tanpa exact owner authorization.
> **Jangan melakukan Git mutation** tanpa instruksi owner untuk exact action. Jangan `git add .`; stage path-spesifik.
> **Stop dan eskalasi bila contract/authority/data-safety ambigu.**