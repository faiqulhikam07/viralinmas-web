# VIRALINMAS Web

Control plane internal VIRALINMAS untuk operasi Payment Bot dan membership Telegram.
Repository ini berisi FastAPI API, dashboard Next.js, shared PostgreSQL models dan
Alembic migrations, Telegram workers, serta deployment tooling Web + Payment.

## Canonical documentation

| Need | Document |
|---|---|
| Product contract | [Master PRD](docs/prd/VIRALINMAS_MASTER_PRD.md) |
| Portfolio status | [Master Checklist](docs/prd/VIRALINMAS_MASTER_CHECKLIST.md) |
| Active Web task | [CURRENT_TASK](docs/CURRENT_TASK.md) |
| Repository rules | [AGENTS.md](AGENTS.md) |
| Project/repo map | [PROJECT_INDEX](docs/workspace/PROJECT_INDEX.md) |
| Current infrastructure | [INFRASTRUCTURE_CURRENT](docs/workspace/INFRASTRUCTURE_CURRENT.md) |
| Data boundaries | [DATA_MAP](docs/workspace/DATA_MAP.md) |
| Fresh PC/warnet | [START_HERE](docs/tools-owner/START_HERE.md) |
| Daily work | [DAILY_WORKFLOW](docs/tools-owner/DAILY_WORKFLOW.md) |
| AI roles and safety | [AI_OPERATING_RULES](docs/tools-owner/AI_OPERATING_RULES.md) |
| Production runbook | [deploy/README.md](deploy/README.md) |

Do not copy active status into this README. Read CURRENT_TASK and Git state at
the start of every task.

## Architecture

```text
Browser
-> Nginx/TLS
   -> Next.js :3000
   -> FastAPI :8000
                  \
Payment Bot ------> shared PostgreSQL
Telegram workers -/
-> Telegram Bot API
```

Production Web and Payment share one PostgreSQL contract. Schema changes are
owned by this repository through Alembic. Payment Bot remains a separate
Telegram runtime.

Technology:

- Backend: Python 3.12, FastAPI, SQLAlchemy 2, Alembic.
- Frontend: Next.js 15, React 19, TypeScript.
- Database: PostgreSQL; Docker Compose development image is PostgreSQL 16.
- Production tooling: PM2, Nginx, Certbot, PostgreSQL client.

See [ARCHITECTURE](docs/architecture/ARCHITECTURE.md),
[DATABASE](docs/architecture/DATABASE.md), and
[SECURITY](docs/architecture/SECURITY.md).

## Repository layout

```text
backend/    FastAPI, models, services, migrations, scripts, tests
frontend/   Next.js routes, components, API clients
scripts/    local development helpers
deploy/     PM2, Nginx, preflight, backup, deployment
docs/       product, workspace, project, architecture, audit, owner workflow
```

## Local start

Prerequisites: Git, Python 3.12, Node.js/npm, and local development PostgreSQL.
Use the validated owner guide:
[docs/tools-owner/START_HERE.md](docs/tools-owner/START_HERE.md).

Short path on Windows:

```powershell
Set-Location C:\dev-vir\viralinmas-web
.\scripts\setup-dev.ps1
```

Run backend and frontend in separate terminals using the commands documented in
START_HERE. Use development credentials only. Telegram live execution remains
off unless an exact non-production task authorizes it.

## Validation

Backend:

```powershell
Set-Location C:\dev-vir\viralinmas-web\backend
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m alembic check
```

Frontend:

```powershell
Set-Location C:\dev-vir\viralinmas-web\frontend
npm.cmd run lint
npm.cmd run build
```

Use targeted tests during iteration and risk-appropriate regression before an
owner checkpoint.

## Safety

- Never commit actual env files, tokens, passwords, keys, database dumps, or
  private Telegram/account data.
- Development must not use production DB or live Telegram recipients.
- Broadcast stays planned until explicit OWNER dispatch.
- Production deploy is a separate owner-approved task with backup and preflight.
- AI does not mutate Git unless owner authorizes the exact action.
- Do not use git add dot; stage reviewed paths explicitly.
