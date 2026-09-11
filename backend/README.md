# VIRALINMAS Backend

FastAPI API untuk control plane VIRALINMAS. Baca master overview di
[`../README.md`](../README.md) dan database contract di
[`../docs/architecture/DATABASE.md`](../docs/architecture/DATABASE.md).

## Stack

- Python 3.12
- FastAPI dan Uvicorn
- SQLAlchemy 2 dan PostgreSQL
- Alembic
- Pydantic Settings
- Pytest

## Setup

```bash
cp .env.example .env
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m alembic upgrade head
```

Pada Windows gunakan `.venv\Scripts\python.exe`.

Root Docker Compose menyediakan PostgreSQL development. Jangan mengarahkan
`DATABASE_URL` ke production.

## Run

```bash
.venv/bin/python -m uvicorn app.main:app --reload --port 8000
```

- API: `http://localhost:8000/api/v1`
- Docs development: `http://localhost:8000/docs`
- Health: `http://localhost:8000/api/v1/health`

API docs dimatikan ketika `APP_ENV=production`.

## Validate

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m alembic check
```

Health HTTP 200 saja belum membuktikan production ready. Periksa payload
application status dan database status.

## Struktur

```text
app/api/v1/       route definitions
app/auth/         session, password, RBAC
app/core/         settings
app/models/       SQLAlchemy models
app/services/     business logic
app/workers/      Telegram/background workers
migrations/       Alembic
scripts/          import, seed, worker, maintenance
tests/            test suite
```
