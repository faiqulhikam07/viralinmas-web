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

Web dan Payment Bot berbagi satu PostgreSQL contract pada production. Perubahan
schema hanya lewat Alembic di repo ini. Setiap bot punya repo/runtime sendiri.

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

| Mau tahu apa? | Baca |
|---|---|
| Project ini untuk apa, arah produk besar | [Master PRD](docs/prd/VIRALINMAS_MASTER_PRD.md) |
| Sudah sampai mana (status semua batch) | [Master Checklist](docs/prd/VIRALINMAS_MASTER_CHECKLIST.md) |
| Task yang sedang dikerjakan sekarang | [CURRENT_TASK](docs/CURRENT_TASK.md) |
| Cara jalankan project di PC ini | [START_HERE](docs/tools-owner/START_HERE.md) |
| Aturan kerja GPT Chat + Agent | [AI_OPERATING_RULES](docs/tools-owner/AI_OPERATING_RULES.md) |
| Aturan continuity semua chat GPT | [VIRALINMAS_GPT_CHAT_RULES](VIRALINMAS_GPT_CHAT_RULES.md) |
| Continuity per domain (WEB/PAYMENT/MEDIA/MENFESS/VPS) | [chat-context](docs/chat-context/) |
| Aturan keras untuk agent yang masuk repo ini | [AGENTS.md](AGENTS.md) |
| Arsitektur teknis sistem | [ARCHITECTURE](docs/architecture/ARCHITECTURE.md) |
| Database/schema/data contract | [DATABASE](docs/architecture/DATABASE.md) |
| Keputusan yang sudah dikunci | [DECISIONS](docs/project/DECISIONS.md) |
| Deployment/production | [DEPLOYMENT](docs/architecture/DEPLOYMENT.md) + [deploy runbook](deploy/README.md) |
| Milestone yang sudah stabil/merged | [CHANGELOG](CHANGELOG.md) |

## Keamanan singkat

- Jangan commit `.env` asli, token, password, key, dump database, atau data pribadi.
- Development tidak boleh memakai production DB atau Telegram live recipients.
- Git mutation dan deploy hanya oleh owner.
- Detail lengkap: [AGENTS.md](AGENTS.md) dan [SECURITY](docs/architecture/SECURITY.md).
