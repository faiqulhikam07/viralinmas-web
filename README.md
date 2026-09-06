# VIRALINMAS Web

Internal management/control plane for the VIRALINMAS ecosystem.

**Current milestone:** Web 1.0A — Foundation

## Architecture

- Frontend: Next.js + TypeScript
- Backend: FastAPI + Python
- DEV Database: PostgreSQL
- Production Payment Bot: remains independent and stays on its verified production runtime until PostgreSQL migration readiness.

## Important Safety Rule

This DEV project must **never** point at Payment Bot production `bot.db`.

## Windows Quick Start

Prerequisites:

- Python 3.12
- Node.js 20+ / npm
- Docker Desktop
- Git

From PowerShell:

```powershell
cd C:\viralinmas-web
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\setup-dev.ps1
```

Run backend (Terminal 1):

```powershell
cd C:\viralinmas-web\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Run frontend (Terminal 2):

```powershell
cd C:\viralinmas-web\frontend
npm run dev
```

Open:

- Web: http://localhost:3000
- API health: http://localhost:8000/api/v1/health
- API docs (DEV): http://localhost:8000/docs

## Milestones

- 1.0A Foundation
- 1.0B Auth + Session + RBAC + Audit
- 1.0C Overview + Bot Registry
- 1.0D Users
- 1.0E Transactions
- 1.0F VIP + Entitlements
- 1.0G Manual Sales + Claims
- 1.0H Rejoin + Legacy Sync
- 1.0I Reports + Notifications + Recovery
