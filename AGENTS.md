# WEB — Agent Rules

Repo: `faiqulhikam07/viralinmas-web`

## 1. Task & sync

- OWNER creates/changes tasks. AI does not invent tasks from PRD, Checklist, TODO, audit, history, or findings.
- Notion `Tugas` is OWNER input/status; `docs/CURRENT_TASK.md` is the GitHub execution ledger. Sync both **at the start and end of every task**.
- Canonical Task ID: `VIR-WEB-###`. Do not put the ID in the task title.
- Status only: `BELUM` = executable, `PARKIR` = do not execute, `DONE` = implementation + required automated tests + merge/push `main` complete.
- Manual OWNER/staging testing does not keep finished AI work `BELUM`. Same-scope finding reopens the same ID; new requirement gets a new task.
- “Selesaikan yang belum” = process all WEB `BELUM` tasks one-by-one until empty or blocked.
- Keep `docs/CURRENT_TASK.md` permanently; `NO ACTIVE TASK` when no BELUM remains.
- Notion ↔ GitHub conflict → **TASK CONFLICT — OWNER DECISION REQUIRED**.


### Master Checklist preservation — OWNER rule

- `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md` is historical documentation for existing WEB domain/item IDs (`PAY-*`, `COM-*`, `AUTH-*`, `OPS-*`, etc.), **not** the execution-task ledger.
- Execution task IDs `VIR-WEB-###` live only in Notion `Tugas` + `docs/CURRENT_TASK.md`; never mirror them as new rows/IDs in Master Checklist.
- When a `VIR-WEB-###` task changes an existing product/domain scope, update only the relevant existing Master Checklist row(s) and their status/summary.
- Never invent a new Master Checklist ID automatically. A new domain/product ID requires explicit OWNER definition.
- Never collapse existing individual rows into ranges such as `PAY-001 s.d. PAY-023`.
- Never delete, renumber, or overwrite old rows merely to simplify documentation; DONE rows remain visible.
- `PLAN` in Master Checklist means unfinished/backlog product scope, not an executable task. It requires a separate OWNER-created `VIR-WEB-###` before execution.
- A bot/domain without an OWNER-provided PRD is not decomposed into feature items. MEDIA, MENFESS, and AUTOPOST/POSTX remain `PLAN — menunggu PRD OWNER`.
- Changing these preservation rules requires explicit OWNER instruction.

### Executor roles

- **GPT Chat:** orchestrator; may edit Notion + GitHub and execute work. It refines raw task input into clear title/scope/guardrails/acceptance, then syncs the same detail to Notion + GitHub before execution/handoff.
- **Work Cloud:** executes from GitHub/cloud.
- **Kilo local:** local + GitHub only; never claims Notion sync. OWNER returns Kilo result to GPT Chat for Notion sync.

## 2. Repository lock

Work only in WEB unless OWNER explicitly authorizes cross-repo scope. Do not inspect/mutate PAYMENT, MEDIA, MENFESS, AUTOPOST, production, or sibling repos merely for context.
Every handoff prompt must name `REPO: WEB`, `GITHUB: faiqulhikam07/viralinmas-web`, local root when relevant, and out-of-scope repos/production.
- Every prompt/handoff to Work, Kilo, or another executor must be sent as **one fenced `text` block**: plain-text, scrollable, and copy-paste-safe. Keep explanation outside the block; never mix chat prose into the executor prompt.

## 3. Git & validation

```text
latest main → optional task branch → implement → test → commit → merge/push main → verify main
```

- **Do not create a PR** unless OWNER explicitly asks or GitHub technically requires it.
- Branch optional; stage exact paths; never `git add .`.
- Never force/reset/rewrite unrelated history or discard unrelated WIP.
- Run focused tests first, then proportional regression. Relevant baseline: backend pytest/Alembic checks and frontend lint/build according to current repo docs.
- Never weaken tests or claim PASS without real evidence.
- Merge/push `main` is not production deployment permission.

## 4. Security & shared contracts

- Never expose/commit env values, tokens, passwords, keys, cookies/sessions, Telegram sessions, DB dumps, recovery material, or user private data.
- DEV/test resources must be isolated from production.
- Preserve current authorization/re-auth/idempotency/security contracts unless the task explicitly changes them.
- Shared PostgreSQL/payment/entitlement contracts must stay compatible with the accepted product design; schema or cross-product contract changes require explicit OWNER scope.

## 5. VPS / production


### Default runtime target — STAGING

- Unless OWNER explicitly says **production/deploy production/update production** (or equivalent), every runtime/live validation target is **STAGING**.
- Coding completion, merge/push `main`, or staging success never implies production permission.
- Staging must use WEB's own isolated checkout/process/env/data and only OWNER-provided staging/test resources for the task.
- Do not borrow PAYMENT/MEDIA/MENFESS/AUTOPOST or production resources as fallback.
- If a required staging resource/config is missing or unclear, stop and ask OWNER rather than substituting production.
- Secrets stay runtime-only; never write token/password/key/session/provider/DB credential values to repo/docs/chat.

Agents do not operate or SSH to VPS in normal workflow.
GPT Chat prepares one copy-paste-safe VPS command block from current VPS rules/state; OWNER runs it and returns output. Work/Kilo return repository/test evidence only.
Production deploy/restart/migration/provider/live payment/Telegram/data mutation requires explicit OWNER permission.

Read `docs/START_HERE.md` first for the current document map.
