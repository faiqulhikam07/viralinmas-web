# VIRALINMAS — AGENTS.md

## Purpose

This file is the mandatory operating procedure for every AI Agent working on VIRALINMAS.

The specific AI product may change:

- ChatGPT / Codex
- Claude / Claude Code
- Gemini
- Devin
- Antigravity
- OpenHands
- Cline
- Cursor
- Other AI Agents

The workflow MUST remain consistent.

**GitHub repository state + project documentation + code + tests are the source of truth.**

Do not rely on conversation memory from another AI account.

---

# 1. Golden Rules

1. Inspect before editing.
2. Follow the existing PRD and project state.
3. Never invent project requirements.
4. Never rewrite unrelated code.
5. Prefer small, reviewable batches.
6. Test meaningful changes.
7. Update the relevant project documentation/checklist after every completed batch.
8. Commit changes with a clear message.
9. Push to the assigned feature branch, not production/main unless explicitly authorized.
10. Never expose secrets.
11. Never print, paste, commit, or report secret values.
12. Never deploy to production merely because code compiles.
13. If a requirement conflicts with security, stop the risky action and report the conflict.
14. If uncertain, inspect the repository and documentation before making assumptions.

---

# 2. Source of Truth Hierarchy

When information conflicts, use this order:

```text
1. Actual production-safe code/configuration
2. Current database/schema/migrations
3. Tests
4. Current PRD/specification
5. Project state/checklist
6. Architecture / technical decision records
7. README / AGENTS.md
8. Chat conversation or AI memory
```

The README and AGENTS.md define project direction and working rules.

They do not override facts found in the actual repository.

---

# 3. Start-of-Task Procedure

Every agent must begin by:

```text
git status
git branch --show-current
git pull --rebase
```

Then inspect:

```text
README.md
AGENTS.md
docs/
PRD
project checklist / project state
recent git history
```

Then determine:

```text
- What product/repository is this?
- What is already complete?
- What is in progress?
- What is pending?
- What is the current branch?
- What task/batch should be continued?
- What dependencies exist?
- What tests already exist?
```

Do not start coding before this inspection.

---

# 4. Task Selection

Choose the smallest logical batch that produces useful progress.

Good:

```text
Implement subscription CRUD backend + migration + tests
```

Bad:

```text
Rewrite the whole subscription system
```

A normal batch should ideally affect a focused set of related files.

Before beginning, check whether another branch/commit already implemented the task.

---

# 5. AI Agent Handoff

When an agent stops or reaches a limit:

```text
Agent A
   |
   +-- code
   +-- tests
   +-- docs/checklist
   +-- commit
   +-- push
   |
   v
GitHub
   |
   v
Agent B
```

Agent B must NOT assume Agent A's conversation history is available.

Agent B reads the repository and continues from GitHub.

---

# 6. Required Completion Procedure

After implementing a batch:

1. Run relevant tests/checks.
2. Inspect the actual diff.
3. Update project state/checklist.
4. Update documentation when behavior or architecture changed.
5. Record known issues.
6. Commit the complete batch.
7. Push the branch.
8. Report exactly what was done and what was not verified.

Example:

```text
git diff --stat
git diff
git status
git add <specific files>
git commit -m "feat: add subscription plan CRUD"
git push
```

Avoid:

```text
git add .
```

when unrelated/unreviewed files may exist.

---

# 7. Git Branch Policy

Recommended:

```text
main              = production
develop/staging   = integration/staging (when used)
feature/*         = new features
fix/*             = bug fixes
chore/*           = maintenance
hotfix/*          = urgent production fixes
```

Agents should normally work on:

```text
feature/<short-name>
fix/<short-name>
```

Never force-push shared branches unless explicitly authorized.

Never delete branches without checking whether another task depends on them.

---

# 8. Pull / Push Safety

Before pushing:

```text
git status
git diff --check
git diff
```

Confirm:

- no secrets
- no unexpected files
- no generated private data
- no database dumps
- no `.env`
- no private keys
- no credentials
- no unrelated destructive change

After pushing, verify the remote branch/commit when practical.

---

# 9. Secrets and Credentials — CRITICAL

The following are NEVER allowed in source control:

```text
.env
.env.production
.env.local
.env.*.local
*.pem
*.key
private keys
database passwords
Telegram bot tokens
payment gateway secrets
API keys
JWT secrets
OAuth client secrets
SSH private keys
```

A safe repository may contain:

```text
.env.example
```

with fake placeholders only.

Example:

```env
TELEGRAM_BOT_TOKEN=
DATABASE_URL=
PAYMENT_API_KEY=
JWT_SECRET=
```

Never use a real token as an example.

---

# 10. AI Rules for Secrets

Agents MUST NOT:

```text
cat .env
printenv
env
echo "$SECRET"
```

or otherwise dump secret values into terminal output, chat, logs, commits, or reports.

If a secret file must exist for runtime, the agent may verify its presence without displaying its contents.

Use:

```text
test -f .env
```

instead of printing it.

Safe:

```text
"Production environment file exists."
```

Unsafe:

```text
"TELEGRAM_BOT_TOKEN=123456:ABC..."
```

NEVER ask the human to paste a real password/token into the AI conversation.

---

# 11. Secret Storage Model

Preferred model:

```text
Source code
    |
    +--> GitHub
    |     (no production secrets)
    |
    +--> CI/CD secrets
    |
    +--> Production server secrets
```

Application secrets should be injected at runtime.

Prefer secret stores / encrypted CI variables / environment variables instead of hardcoding credentials.

---

# 12. Local Development

Use:

```text
.env.example
.env.local
```

Real local `.env` files remain untracked.

Recommended `.gitignore` includes:

```gitignore
.env
.env.*
!.env.example
*.pem
*.key
secrets/
```

Adjust only if the repository has a documented exception.

---

# 13. Production Deployment Security

Preferred lifecycle:

```text
AI Agent
   |
   v
feature branch
   |
   v
Tests / CI
   |
   v
Pull Request
   |
   v
Human review
   |
   v
main
   |
   v
Production deployment
```

Do not make production deployment depend solely on an AI Agent's claim that the task is complete.

Production should require a separate gate.

---

# 14. Recommended Deployment Environments

Use:

```text
development
staging
production
```

Recommended behavior:

```text
feature branch
    -> CI/tests

staging
    -> automatic or controlled deployment

production
    -> approval + deployment
```

Use GitHub Environments and deployment protection where available.

Do not allow arbitrary branches to deploy production.

GitHub environments can restrict deployment branches, require approvals, and limit access to environment secrets. Environment secrets become available only to jobs that reference the environment and pass its protection rules. See GitHub's deployment-environment documentation.

---

# 15. Production Deployment — Human Approval

Default rule:

**AI may prepare production deployment, but human approval is required for production.**

Exceptions must be explicitly documented for specific low-risk services.

Recommended:

```text
AI
  |
  +--> build
  +--> test
  +--> prepare deployment
  |
  v
Human approval
  |
  v
Production
```

For a solo developer, the human approval is YOU.

---

# 16. VPS Deployment

For a VPS deployment, prefer:

```text
Dedicated deployment user
+
SSH key authentication
+
limited sudo permissions
+
deployment script
```

Avoid:

```text
root password stored in GitHub
root password stored in .env committed to Git
AI repeatedly logging in as root
```

The deployment account should have only the permissions required to deploy the target application.

Do not give an AI Agent unrestricted root access unless there is a documented emergency procedure and explicit approval.

---

# 17. Production Secrets on VPS

A practical model:

```text
/opt/viralinmas/app
/opt/viralinmas/config/.env.production
```

The production secret file should be readable only by the required service/deployment account.

Example concept:

```text
owner: restricted service/deploy account
permissions: restrictive
```

Do not commit this file.

The exact path/permissions must match the server's actual architecture.

---

# 18. Deployment Scripts

Prefer an explicit deployment command/script:

```text
./scripts/deploy-production.sh
```

The script should perform controlled steps such as:

```text
preflight
pull/fetch expected revision
install/build
migrate safely
restart service
health check
report result
```

Avoid long, manually copied production commands in AI conversations.

The deployment script becomes another audited source of truth.

---

# 19. Database Deployment Safety

Agents must assume production data is valuable.

Before database changes:

```text
inspect migration
check backward compatibility
check destructive operations
verify backup strategy
```

Never execute destructive production SQL merely to "make the tests pass".

Examples requiring extra caution:

```text
DROP TABLE
DROP DATABASE
TRUNCATE
mass DELETE
destructive migrations
irreversible data transforms
```

For destructive changes, stop and request explicit human authorization unless the repository already contains an established automated migration policy for that exact change.

---

# 20. Rollback

Every production deployment should have a rollback path.

Possible strategies:

```text
previous Git commit
previous Docker image
previous release artifact
database rollback/migration strategy
```

Agents should know:

```text
How was the previous version deployed?
How can the application be restarted?
How can the last release be restored?
```

If no rollback exists, document that as a release risk.

---

# 21. Logs and Diagnostics

Agents may inspect logs for debugging, but must assume logs can contain secrets.

Before reporting logs:

- redact tokens
- redact passwords
- redact authorization headers
- redact cookies
- redact private user data

Never paste an entire production log into an AI conversation without checking for sensitive information.

Prefer targeted commands:

```text
tail -n 100
grep for a specific error
journalctl with a narrow time window
```

rather than dumping huge logs.

---

# 22. Telegram / Payment / External API Security

Treat these as production credentials:

```text
Telegram Bot Token
Payment API Key
Payment Secret
Webhook Secret
OAuth credentials
Social-media access tokens
Cloudflare/API tokens
```

Never place them in:

- source code
- README
- screenshots
- issue descriptions
- pull request comments
- AI prompts
- public logs

---

# 23. CI/CD Security

CI should run:

```text
lint
type checks (where applicable)
unit tests
integration tests (where applicable)
build
dependency/security checks
secret checks
```

Only deploy if required checks pass.

Use least privilege for GitHub Actions permissions.

Do not grant:

```yaml
permissions: write-all
```

without a documented reason.

Give workflows only the permissions they require.

---

# 24. Deployment Authentication

When a cloud provider supports GitHub OIDC, prefer short-lived federated credentials rather than long-lived cloud credentials.

For a basic VPS that does not support OIDC, use a dedicated deployment identity with the minimum required SSH permissions.

Never store long-lived root credentials in the repository.

---

# 25. Concurrent Agent Protection

Multiple agents may work on VIRALINMAS.

Before editing:

```text
check current branch
check git status
pull/rebase
check recent commits
```

Do not assume another agent has not changed the same files.

Avoid two agents editing the same feature simultaneously unless explicitly coordinated.

If conflicts occur:

```text
stop
inspect
resolve carefully
run tests
```

Do not blindly accept "ours" or "theirs".

---

# 26. Documentation Is Part of the Deliverable

After every completed feature/batch, update the correct project tracking document.

At minimum keep:

```text
README.md
docs/PROJECT_STATE.md
docs/ROADMAP.md
docs/DECISIONS.md
CHANGELOG.md
```

Not every batch must modify every file.

Update only what is affected.

The important rule is:

**The next AI Agent must be able to understand the current state from the repository without the previous agent's conversation.**

---

# 27. Project State Rules

Use explicit statuses:

```text
DONE
IN PROGRESS
PLANNED
BLOCKED
EXPERIMENTAL
DEPRECATED
```

When something is truly verified, mark:

```text
DONE
```

When code exists but testing is incomplete:

```text
IN PROGRESS
```

Do not mark work as complete based solely on code generation.

---

# 28. Decision Log

When an important architecture decision is made, record it in:

```text
docs/DECISIONS.md
```

Example:

```text
Decision:
Use PostgreSQL for centralized product metadata.

Reason:
Need stronger relational integrity and future SaaS scaling.

Date:
YYYY-MM-DD

Status:
Accepted
```

This prevents different AI Agents from repeatedly proposing conflicting architectures.

---

# 29. AI Behavior When Uncertain

If the Agent discovers:

- contradictory documentation
- dangerous production state
- unknown credential usage
- unclear migration behavior
- missing tests for high-risk code
- unclear deployment path

the Agent should NOT invent an answer.

It should:

```text
inspect
document the uncertainty
choose the safest non-destructive action
report the issue
```

---

# 30. Universal Handoff Prompt

Use this prompt with any AI Agent:

```text
You are joining the VIRALINMAS project as a new AI Agent.

Do not rely on previous AI conversation memory.

First inspect the repository and current Git state.

Read:
- README.md
- AGENTS.md
- relevant PRD/spec
- docs/PROJECT_STATE.md
- docs/ROADMAP.md
- docs/DECISIONS.md
- recent git history

Then determine:
1. what the project is,
2. what has already been completed,
3. what is currently in progress,
4. what remains,
5. what the most appropriate next batch is.

Continue the project from the current GitHub state.

Follow the existing PRD and repository architecture.
Do not rewrite unrelated code.
Do not create duplicate implementations.
Do not expose secrets or ask me to paste credentials.
Do not read or print secret values.
Use a focused, reviewable batch.
Run the appropriate tests/checks.
Before completion, update the relevant project state/checklist and documentation.
Commit the completed batch and push it to the appropriate feature/fix branch.

At the end, report:
- what changed,
- files changed,
- database changes,
- API changes,
- tests/checks run,
- remaining issues,
- documentation updated,
- commit hash,
- recommended next task.

If production deployment is relevant, prepare it but do not deploy to production without the project's explicit production approval procedure.
```

---

# 31. Short Daily Prompt

Once the repository already follows this SOP:

```text
Cek project dan Git state.

Baca README, AGENTS.md, PRD, project state/checklist, dan recent commits.

Lanjutkan project dari checkpoint terakhir.
Kerjakan batch berikutnya yang paling tepat.
Sesuaikan dengan PRD dan arsitektur yang sudah ada.
Jangan rewrite bagian yang tidak terkait.
Test perubahan.
Update checklist/status/docs setelah batch selesai.
Commit dan push ke branch yang sesuai.

Jangan expose secrets.
Jangan membaca atau menampilkan nilai .env/token/password.
Jangan deploy production tanpa approval.
```

---

# 32. Definition of Done for AI Agents

A task is DONE only when:

```text
Requirement understood
        +
Correct implementation
        +
Relevant tests/checks passed
        +
No known secret leakage
        +
No unrelated destructive changes
        +
Docs/checklist updated
        +
Git diff reviewed
        +
Commit created
        +
Branch pushed
```

---

# 33. Core Principle

> **AI Agents are replaceable workers. GitHub + documentation + tests + secure infrastructure are the continuity layer of VIRALINMAS.**

The project must remain understandable and operable even when the current AI Agent disappears, reaches its limit, changes model, or is replaced by another tool.
