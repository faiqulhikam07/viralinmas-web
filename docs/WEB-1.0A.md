# WEB 1.0A — Foundation

## Scope

- Separate `viralinmas-web` repository.
- FastAPI backend.
- Next.js + TypeScript frontend.
- PostgreSQL DEV using Docker Compose.
- Standard health response.
- Alembic migration foundation.
- No production Payment Bot DB access.

## Acceptance

1. PostgreSQL container is healthy.
2. `GET /api/v1/health` reports database `ok`.
3. Frontend loads on port 3000 and shows API/database status.
4. `.env` and `.env.local` are ignored by Git.
5. Backend tests pass.
6. Production `bot.db` is not copied into this repo.

## Next

WEB 1.0B: Authentication, secure session, OWNER RBAC, audit log foundation.
