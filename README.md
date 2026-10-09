# VIRALINMAS Web

Control plane internal VIRALINMAS untuk mengelola operasi Payment Bot dan
membership Telegram: dashboard owner/admin, API, shared PostgreSQL schema,
Telegram workers, backup, dan operational monitoring.

## Hubungan antar project

| Project | Peran | Repo |
|---|---|---|
| **viralinmas-web** (ini) | Control plane: API, dashboard, shared PostgreSQL schema (authority Alembic), workers, deployment tooling | `C:\dev-vir\viralinmas-web` |
| **payment-bot** | Runtime Telegram Payment (business logic baseline) | `C:\dev-vir\payment-bot` |
| **media-bot** | Runtime Telegram media (SQLite sendiri) | `C:\dev-vir\media-bot` |
| **menfess** | Runtime Telegram menfess (database sendiri) | `C:\dev-vir\menfess` |
| **autopost-bot** | OWNER-only Telegram operations console untuk X/campaign/queue | `C:\dev-vir\autopost-bot` |
| **viralinmas-ops** | OWNER-only VPS/control-plane bot | `C:\dev-vir\viralinmas-ops` |

Web dan Payment Bot berbagi satu PostgreSQL contract pada production. Perubahan
schema shared hanya lewat Alembic di repo WEB. Setiap bot punya repo/runtime sendiri.
Repo WEB juga menjadi rumah **Owner Handbook lintas seluruh VIRALINMAS**; exact source/task tiap produk tetap berada di repo masing-masing.

## Stack

- Backend: Python 3.12, FastAPI, SQLAlchemy 2, Alembic.
- Frontend: Next.js 15, React 19, TypeScript.
- Database: PostgreSQL (dev Docker Compose: PostgreSQL 16).
- Production tooling: PM2, Nginx, Certbot, PostgreSQL client.

```text
Browser → Nginx/TLS → Next.js :3000 + FastAPI :8000 → shared PostgreSQL
Payment Bot + Telegram workers → shared PostgreSQL → Telegram Bot API
```

## Struktur repo

```text
backend/    FastAPI, models, services, migrations, scripts, tests
frontend/   Next.js routes, components, API clients
scripts/    local development helpers
deploy/     PM2, Nginx, preflight, backup, deployment
docs/       product, architecture, project, workspace, runbooks, archive
```

## Peta dokumen — mau tahu apa, baca apa

### OWNER

| Mau tahu apa? | Baca |
|---|---|
| Portfolio/status fitur/task yang nyaman dibaca | **Notion VIRALINMAS** |
| Setup PC/warnet, dependency, Git mode, executor/testing, security owner | [OWNER_HANDBOOK](docs/OWNER_HANDBOOK.md) |
| Task WEB yang sedang aktif | [CURRENT_TASK](docs/CURRENT_TASK.md) |
| Arah produk WEB | [Master PRD](docs/prd/VIRALINMAS_MASTER_PRD.md) |
| Ringkasan area WEB | [Master Checklist](docs/prd/VIRALINMAS_MASTER_CHECKLIST.md) |

### GPT / Agent WEB

Mulai dari [AGENTS.md](AGENTS.md) → [docs/START_HERE.md](docs/START_HERE.md) → current task/checklist/PRD yang relevan. Buka DESIGN/ARCHITECTURE/OPERATIONS/audit hanya sesuai impact task.

Archive/audit/history bukan startup docs dan tidak boleh mengalahkan current GitHub/Notion state.

## Keamanan singkat

- Jangan commit `.env` asli, token, password, key, dump database, atau data pribadi.
- Development tidak boleh memakai production DB atau Telegram live recipients.
- Default Git mode saat ini **AGENT-AUTO**; OWNER dapat override ke OWNER-MANUAL. Deploy/production tetap memerlukan izin OWNER eksplisit.
- Detail lengkap: [AGENTS.md](AGENTS.md) dan [SECURITY](docs/architecture/SECURITY.md).
