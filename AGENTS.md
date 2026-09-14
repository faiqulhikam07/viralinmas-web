# VIRALINMAS Agent Rules

These hard rules apply to humans and AI working in this repository.

## Source of truth

When information conflicts, use this order:

1. Latest explicit owner decision.
2. `docs/prd/VIRALINMAS_MASTER_PRD.md` for product contract.
3. `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md` for portfolio status.
4. `docs/CURRENT_TASK.md` for the active Web task.
5. `docs/project/DECISIONS.md` and `MIGRATION_PARITY.md`.
6. Source, migrations, automated tests, and Git history for implementation facts.
7. Architecture/runbook docs.
8. Archived docs only as historical reference.

Use `UNVERIFIED` or `TODO: NEED TO VERIFY` when evidence is absent.

## Start of task

Read-only checks:

```powershell
git status --short
git branch --show-current
git log -1 --oneline
git remote -v
```

Read AGENTS, CURRENT_TASK, the relevant architecture/decision docs, and the
source/tests in scope. Do not pull/rebase automatically over local changes.

## Hard safety rules

- Do not expose or commit actual env files, tokens, database credentials,
  cookies, SSH/private keys, Telegram sessions, private identifiers, database
  dumps, recovery data, or user data.
- Do not use production DB, live Telegram, payment, VPS, migration, deploy, or
  destructive actions without exact owner authorization.
- Do not perform Git mutation unless the owner authorizes the exact action.
- Never use `git add .`; owner stages reviewed paths explicitly.
- Do not reset, clean, overwrite, or discard local WIP.
- One writer per file/domain.
- Do not claim test, staging, push, merge, deploy, or production success without
  evidence from the matching environment.

Canonical AI roles and workflow:

- `docs/tools-owner/AI_OPERATING_RULES.md`
- `docs/tools-owner/DAILY_WORKFLOW.md`

## Scope and implementation

- Use the smallest coherent feature slice.
- Preserve existing behavior and public/shared contracts.
- Do not change framework, dependency, schema, or architecture broadly without
  owner approval.
- Shared PostgreSQL changes require Alembic migration in this repository and a
  Payment Bot compatibility check.
- Do not modify generated output manually.
- Keep Telegram live execution off in development.

## Critical shared contracts

- Web and Payment production use one PostgreSQL contract.
- Effective entitlement is active only when status is active and expiry is null
  or in the future.
- Package duration null means lifetime; finite duration is 1 to 3650 days.
- Reminder uniqueness includes entitlement, reminder day, and expiry snapshot.
- Broadcast remains planned until explicit OWNER dispatch.
- HTTP 429 may be scheduled for retry; timeout/network ambiguity must not cause
  an automatic blind resend.

## Validation

Backend:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m alembic check
```

Frontend:

```powershell
Set-Location frontend
npm.cmd run lint
npm.cmd run build
```

Deployment files require shell/config validation when changed. Run targeted
checks first, then regression proportional to risk. Do not weaken tests to make
incorrect behavior pass.

## Documentation ownership

- Product direction: Master PRD.
- Portfolio progress: Master Checklist.
- Active Web task only: `docs/CURRENT_TASK.md`.
- Stable/merged milestone only: root CHANGELOG.
- Important decisions: DECISIONS.
- Technical behavior: architecture/domain docs.
- Production commands: runbook next to deployment scripts.

README is a short map, not a status log. Archived docs are not current policy.

## Production and Git

Production deployment is performed by an authorized human after exact path/env
verification, backup, preflight, migration review, and readiness checks. Do not
weaken execution gates, permission checks, recipient isolation, or rollback
requirements.

Before an owner Git checkpoint:

```powershell
git diff --check
git status --short
git diff --stat
git diff
```

Handoff reports changed files, tests, schema/API/Telegram impact, known risks,
Git status, and what remains unverified.
