# VIRALINMAS Agent Rules

Hard rules untuk setiap agent/AI yang bekerja di repository ini. Tutorial
setup ada di [docs/tools-owner/START_HERE.md](docs/tools-owner/START_HERE.md);
workflow AI canonical ada di
[docs/tools-owner/AI_OPERATING_RULES.md](docs/tools-owner/AI_OPERATING_RULES.md).

## Source of truth

Saat informasi konflik, urutan kebenaran:

1. Keputusan owner terbaru yang eksplisit.
2. `docs/prd/VIRALINMAS_MASTER_PRD.md` — product contract.
3. `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md` — portfolio status.
4. `docs/CURRENT_TASK.md` — task aktif repo ini.
5. `docs/project/DECISIONS.md` dan `docs/project/MIGRATION_PARITY.md`.
6. Source, migrations, automated tests, Git history — fakta implementasi.
7. Architecture/runbook docs.
8. `docs/archive/` — historis saja.

Tanpa evidence: tulis `UNVERIFIED` / `TODO: NEED TO VERIFY`. Jangan menebak.

## Hard safety rules

- Jangan expose/commit env asli, token, password, key, cookie, Telegram
  session, dump database, recovery data, atau data user.
- Jangan sentuh production DB, live Telegram/payment, VPS, migration, deploy,
  atau destructive action tanpa exact owner authorization.
- Jangan melakukan Git mutation tanpa instruksi owner untuk exact action.
  Jangan `git add .`; stage path-spesifik.
- Jangan reset/clean/overwrite/discard WIP lokal.
- Satu writer per file/domain.
- Jangan claim success tanpa evidence dari environment yang sesuai.
- Stop dan eskalasi bila contract/authority/data-safety ambigu.

## Scope

- Smallest coherent feature slice; jangan broaden scope.
- Preserve existing behavior dan public/shared contracts.
- Framework/dependency/schema/architecture besar butuh owner approval.
- Shared PostgreSQL changes lewat Alembic di repo ini + compatibility check
  Payment Bot.
- Automated testing semaksimal mungkin (unit/integration, mock/fake, disposable
  PG, lint/build). Manual test owner hanya jika benar-benar tidak bisa
  diotomasi — nyatakan `BUTUH TEST OWNER: YA` + alasan.
- Telegram live bukan gate rutin; gunakan mock/fake/staging (policy lengkap di
  AI_OPERATING_RULES).

## Critical shared contracts

- Web dan Payment production memakai satu PostgreSQL contract.
- Entitlement aktif hanya jika status active dan expiry null/future.
- Package duration null = lifetime; finite duration 1–3650 hari.
- Broadcast tetap `planned` sampai OWNER dispatch eksplisit.
- HTTP 429 boleh dijadwalkan retry; timeout/network ambiguity tidak boleh
  memicu automatic blind resend.

## Start of task

Read-only:

```powershell
git status --short; git branch --show-current; git log -1 --oneline; git remote -v
```

Lalu baca AGENTS, CURRENT_TASK, docs yang relevan, dan source/test dalam scope.

## Validation baseline

Command lengkap ada di [START_HERE bagian 8](docs/tools-owner/START_HERE.md):
backend `pytest -q` + `alembic check`; frontend `npm run lint` + `npm run build`.
Jalankan targeted test dulu, regression sesuai risiko. Jangan melemahkan test
agar perilaku salah lolos.

## Documentation ownership

- Active task: `docs/CURRENT_TASK.md` (satu-satunya).
- Portfolio: Master Checklist; product: Master PRD.
- Stable/merged milestone: root CHANGELOG.
- Decisions: `docs/project/DECISIONS.md`.
- Owner command/tutorial: `docs/tools-owner/START_HERE.md`.
- README = peta singkat, bukan status log.
- `docs/archive/` dan `docs/audits/` = historis, bukan policy aktif.

## Production dan Git

Production deployment dilakukan manusia berizin setelah verifikasi path/env,
backup, preflight, dan migration review. Jangan melemahkan execution gates,
permission checks, recipient isolation, atau rollback requirements.
