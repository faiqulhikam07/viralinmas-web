# VIRALINMAS — Tools Owner Cheat Sheet

Quick reference for tool selection, model map, repo paths, and daily run.

## Authority

**GPT Chat / ChatGPT = Primary Technical Lead**. Owner = final authority for commit, push, merge, deploy, production, secrets, destructive actions.

## Decision Table

| Task | Default Tool |
|---|---|
| Docs, README, rename, mechanical text | Copilot |
| Frontend visual/CSS/component wiring | Copilot atau Kilo + MiMo; Muse untuk screenshot |
| Routine backend CRUD/API/tests | Kilo + MiMo |
| Heavy backend, payment, lifecycle | Kilo + Claude Sonnet 4.5 Thinking Agentic |
| Heavy fallback | Kilo + Nemotron Ultra |
| Ambiguous/manual intervention | GPT Chat + owner |
| Large autonomous cross-domain job | ChatGPT Work bila GPT Chat menyatakan justified |
| Commit, push, merge, deploy, production | Owner only |

## Verified Model Map (9Router)

| Model | ID | Use |
|---|---|---|
| Claude Sonnet 4.5 — Thinking Agentic | `kr/claude-sonnet-4.5-thinking-agentic` | Heavy backend, package/payment, transaction, complex tests |
| Nemotron Ultra — Heavy | `oc/nemotron-3-ultra-free` | Heavy fallback, audit, worker, concurrency |
| MiMo Free — Daily | `oc/mimo-v2.5-free` | Daily coding, CRUD, API, tests, frontend |
| Muse Spark 1.3 — Vision | `oc/muse-spark-1.3-contributor-free` | Screenshot/visual UI audit |
| Big Pickle — Emergency | `oc/big-pickle` | Emergency fallback only |

Nemotron upstream dapat sementara mengembalikan HTTP 502 overloaded. Jangan merekomendasikan Claude Opus 4.8/5.

## 9Router

Local model gateway/router — **bukan coding agent**.

```text
Endpoint : http://127.0.0.1:20128/v1
Dashboard: http://127.0.0.1:20128
```

Start:

```powershell
9router.cmd --host 127.0.0.1 --port 20128
```

Jangan bind `0.0.0.0`. Helper: `C:\dev-vir\RUN-9ROUTER.cmd`. Jalankan di Windows Terminal terpisah dari terminal project.

## Repo Paths

| Project | GitHub | Local | VPS Target |
|---|---|---|---|
| Web | `faiqulhikam07/viralinmas-web` | `C:\dev-vir\viralinmas-web` | `/root/viralinmas/viralinmas-web` |
| Payment Bot | `faiqulhikam07/payment-bot` | `C:\dev-vir\payment-bot` | `/root/viralinmas/payment-bot` |
| Media Bot | `faiqulhikam07/media-bot` | `C:\dev-vir\media-bot` | `/root/viralinmas/media-bot` |

Jangan buat `.git` di `C:\dev-vir`.

## Common Commands

### Pre-task check

```powershell
git status
git branch --show-current
git log --oneline -10
```

### Backend test (Windows)

```powershell
cd C:\dev-vir\viralinmas-web\backend
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m alembic check
```

### Frontend check

```powershell
cd C:\dev-vir\viralinmas-web\frontend
npm.cmd run lint
npm.cmd run build
```

### Deployment script validation

```powershell
bash -n deploy/scripts/*.sh
```

### Git diff check before commit

```powershell
git diff --check
git status --short
git diff --stat
```

### Path-specific staging

```powershell
git add path\file1 path\file2
git diff --cached --check
git diff --cached --stat
```

Jangan gunakan `git add .`.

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

Browser: `http://localhost:3000`.

## Fresh PC / Warnet Quick Start

1. Install required software → `docs/tools-owner/START_HERE.md`
2. Clone repo → `git clone https://github.com/faiqulhikam07/viralinmas-web.git`
3. Read AI operating rules → `docs/tools-owner/VIRALINMAS_AI_OPERATING_RULES.md`
4. Read current task → `docs/project/CURRENT_TASK.md`
5. Open GPT Chat as Technical Lead
6. Start 9Router if using Kilo

## One-Writer Rule

Satu writer per file/domain. Frontend dan backend boleh paralel hanya jika scope path terpisah. Jangan biarkan dua agent mengedit file backend yang sama.

## Secret Safety

Never put API keys, passwords, Telegram tokens, payment secrets, VPS credentials, private keys, cookies, backup codes, database dumps, atau production data di repository, prompt, chat, atau log. Gunakan `.env.example` dengan nilai kosong/fake.

## Security & Recovery

Untuk backup, VPS backup, account compromise resilience, warnet security, laptop baseline, monthly checklist, dan emergency recovery:

→ [`OWNER_SECURITY_RECOVERY.md`](OWNER_SECURITY_RECOVERY.md)
