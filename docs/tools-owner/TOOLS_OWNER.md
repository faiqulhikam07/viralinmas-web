# VIRALINMAS — TOOLS OWNER

Dokumen owner-only untuk memilih AI executor, menjalankan development lokal,
berpindah PC, dan menjaga secrets. Bahasa teknis, path, command, model ID, dan
environment variable dipertahankan apa adanya agar mudah dicopy-paste.

## Authority

**GPT Chat / ChatGPT adalah primary technical lead dan source of truth.**
GPT Chat memahami konteks, menentukan roadmap, scope, risiko, executor, model,
acceptance criteria, test policy, dan keputusan FIX/PASS/COMMIT/NEXT. GPT Chat
tidak otomatis menjadi coding executor.

Jika rekomendasi agent bertentangan dengan scope/manual yang disetujui GPT Chat,
stop dan kembalikan konflik ke GPT Chat.

**Owner tetap final authority** untuk:

- `git commit`, `git push`, merge;
- deploy dan production verification;
- production database, Telegram live, dan payment live;
- secrets serta destructive actions.

## Executor Policy

### Kilo Code — primary local coding agent

Kilo menerima bounded prompt dari GPT Chat dan biasanya menangani satu feature
slice/batch: inspeksi repository, backend/frontend implementation, targeted
tests, refactor dalam scope, dan local validation.

Kilo tidak boleh memperluas scope, deploy, mengakses production, commit/push
tanpa izin eksplisit, atau mereset/clean/restore perubahan owner. Jika session
terlalu besar atau stall, mulai session baru dari `git status` dan `git diff`;
jangan mengulang pekerjaan dari nol.

### ChatGPT Work — special heavy executor

Gunakan hanya bila justified untuk audit multi-file besar, multi-service,
architecture sulit, payment/financial consistency, security, concurrency,
idempotency, migration, atau autonomous execution panjang. Work bukan default
dan bukan otomatis lebih baik daripada Kilo.

### GitHub Copilot — light/mechanical executor

Gunakan untuk autocomplete, repetitive code, CSS, docs, rename, simple
component/API wiring, lint/type fix, dan test kecil. Jangan assign sendirian
payment consistency, concurrency, transaction recovery, production migration,
atau security-critical backend.

### Decision table

| Pekerjaan | Executor |
|---|---|
| Docs, README, rename, mechanical text | Copilot |
| Frontend visual/CSS/component wiring | Copilot atau Kilo + MiMo; Muse untuk screenshot |
| Routine backend CRUD/API/tests | Kilo + MiMo |
| Heavy backend, payment, lifecycle | Kilo + Claude Sonnet 4.5 Thinking Agentic |
| Heavy fallback | Kilo + Nemotron Ultra |
| Ambiguous/manual intervention | GPT Chat + owner |
| Large autonomous cross-domain job | ChatGPT Work bila GPT Chat menyatakan justified |
| Commit, push, merge, deploy, production | Owner only |

Pemilihan tidak berdasarkan “free vs paid” saja. Pertimbangkan risiko,
kompleksitas, jumlah file, domain, kebutuhan tool, entitlement model, quota,
dan provider health.

## 9Router

9Router **bukan coding agent**. Ia adalah local model gateway/router yang
dipakai Kilo.

Endpoint:

```text
http://127.0.0.1:20128/v1
```

Dashboard:

```text
http://127.0.0.1:20128
```

Selalu jalankan local-only di Windows Terminal/PowerShell terpisah dari
terminal project:

```powershell
9router.cmd --host 127.0.0.1 --port 20128
```

Jangan bind `0.0.0.0` untuk development normal. Jika tersedia, gunakan helper
`C:\dev-vir\RUN-9ROUTER.cmd` dengan isi:

```bat
@echo off
title VIRALINMAS - 9Router
echo ==========================================
echo   VIRALINMAS - 9Router Gateway
echo ==========================================
echo.
echo Dashboard : http://localhost:20128
echo API       : http://localhost:20128/v1
echo Binding   : LOCAL ONLY (127.0.0.1)
echo.
echo Jangan tutup window ini selama AI dipakai.
echo ==========================================
echo.
9router.cmd --host 127.0.0.1 --port 20128
echo.
echo 9Router berhenti.
pause
```

Jangan simpan API key/token di repository. 9Router memperingatkan bahwa
subscription/OAuth session provider mungkin tidak resmi untuk proxy/router dan
account dapat dibatasi; bila praktis, gunakan secondary/dev account untuk
koneksi eksperimental.

## Model Policy

Model di catalog belum tentu entitled. Catalog presence != account
entitlement. Candidate model wajib smoke-test sebelum disebut verified.

### Verified current models

| Model | ID | Use |
|---|---|---|
| Claude Sonnet 4.5 — Thinking Agentic | `kr/claude-sonnet-4.5-thinking-agentic` | Heavy backend, package/payment, transaction, complex tests |
| Nemotron Ultra — Heavy | `oc/nemotron-3-ultra-free` | Heavy fallback, audit, worker, concurrency |
| MiMo Free — Daily | `oc/mimo-v2.5-free` | Daily coding, CRUD, API, tests, frontend |
| Muse Spark 1.3 — Vision | `oc/muse-spark-1.3-contributor-free` | Screenshot/visual UI audit |
| Big Pickle — Emergency | `oc/big-pickle` | Emergency fallback only |

Nemotron upstream dapat sementara mengembalikan HTTP 502 overloaded. Jangan
mempresentasikan Claude Opus 4.8/5 sebagai working/recommended: pengujian
account saat ini menghasilkan `Kiro INVALID_MODEL_ID`.

## One-writer and Parallel Work

Satu writer per file/domain. Frontend dan backend boleh paralel hanya jika scope
path terpisah, misalnya:

```text
C:\dev-vir\viralinmas-web      -> frontend/**
C:\dev-vir\viralinmas-web-b08   -> backend/**
Copilot docs                    -> README.md / docs/**
```

Jangan biarkan dua agent mengedit file backend yang sama. Commit path-specific;
jangan pernah memakai `git add .`.

## Daily Run

### 9Router — external Windows Terminal

```powershell
9router.cmd --host 127.0.0.1 --port 20128
```

### Backend — VS Code PowerShell

```powershell
Set-Location C:\dev-vir\viralinmas-web\backend
Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
Remove-Item Env:APP_ENV -ErrorAction SilentlyContinue
Remove-Item Env:B07_POSTGRES_TEST -ErrorAction SilentlyContinue
Remove-Item Env:B04H_POSTGRES_TEST -ErrorAction SilentlyContinue
Remove-Item Env:B03F_POSTGRES_TEST -ErrorAction SilentlyContinue
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### Frontend — VS Code PowerShell

```powershell
Set-Location C:\dev-vir\viralinmas-web\frontend
npm.cmd run dev -- --hostname 127.0.0.1 --port 3000
```

Browser: `http://localhost:3000`. 9Router persistent dan harus tetap di
terminal eksternal; jangan mencampurnya dengan BE/FE/test terminal.

## SOP — Lanjut VIRALINMAS di Warnet / PC Baru

Anggap PC tersebut untrusted. Jangan menyimpan permanen production `.env`,
Telegram bot token, payment gateway secret, VPS private key, backup code,
primary credentials, atau data backup. Gunakan credential temporary/dev.

### Sebelum berangkat

Siapkan GitHub access, URL repository, README terbaru, dua dokumen tools owner,
task/handoff aktif, dan temporary credentials secara terpisah.

### Check dan workspace

```powershell
git --version
python --version
node --version
npm.cmd --version
code --version
mkdir C:\dev-vir
Set-Location C:\dev-vir
git clone https://github.com/faiqulhikam07/viralinmas-web.git
code C:\dev-vir\viralinmas-web
```

Install Git, supported Python, Node.js, VS Code, Kilo Code, GitHub Copilot,
Python extension, dan extension repository yang diperlukan. Clone hanya repo
yang diperlukan; jangan clone secret backup/private files.

Baca berurutan: `README.md`, `AGENTS.md`,
`docs/tools-owner/VIRALINMAS_GPT_CHAT_MANUAL.md`,
`docs/tools-owner/TOOLS_OWNER.md`, lalu task/handoff aktif.

### Setup dan verify sebelum coding

Jalankan 9Router local-only bila diperlukan. Kilo provider memakai base URL
`http://127.0.0.1:20128/v1`; config berada di user profile, bukan repository.
Restore dependency dari lockfile/project policy; jangan copy blind `venv` atau
`node_modules`.

```powershell
git status --short
git branch --show-current
git remote -v
```

Minta GPT Chat mengonfirmasi status, branch/worktree, scope, executor, model,
dan bounded prompt sebelum coding.

### Sebelum meninggalkan PC

Commit/push hanya setelah owner review. Hapus temporary `.env`, downloaded
secrets, copied SSH keys, dan provider sessions; logout GitHub/Kiro; clear
clipboard; tutup VS Code; hapus working folder bila PC tidak persistent;
empty Recycle Bin bila sesuai. Jangan mengandalkan browser logout saja karena
secret dapat tersimpan di disk. Pastikan remote Git state sudah dikonfirmasi
sebelum menghapus workspace.

## Secret Safety

Never put API keys, passwords, Telegram tokens, payment secrets, VPS
credentials, private keys, cookies, backup codes, database dumps, atau
production data di README, prompt, chat, log, atau repository. Gunakan
`.env.example` dengan nilai kosong/fake dan redact log sebelum dibagikan.

Detail manual kerja GPT Chat dan format prompt ada di
[`VIRALINMAS_GPT_CHAT_MANUAL.md`](VIRALINMAS_GPT_CHAT_MANUAL.md).
