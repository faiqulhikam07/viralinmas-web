# VIRALINMAS — AI OPERATING RULES

> **LEGACY — DO NOT USE AS CURRENT POLICY.** Canonical policy sekarang berada
> di [`AI_OPERATING_RULES.md`](AI_OPERATING_RULES.md). Isi di bawah dipertahankan
> sementara sebagai historical reference dan dapat memuat model/provider yang
> sudah berubah.

**Status:** LEGACY — historical reference only
**Updated:** 2026-09-13
**Applies to:** `viralinmas-web`, `payment-bot`, `media-bot`, and related VIRALINMAS work.

## 1. Primary Authority

### GPT Chat = Primary Technical Lead

GPT Chat is the primary technical lead and continuity owner for VIRALINMAS.

Main responsibilities:
- understand current project state, roadmap, branch, and batch;
- decide scope, risk, and whether work is single-repo or cross-repo;
- choose the right executor/model;
- write implementation/review prompts;
- review reports, diffs, tests, migrations, and risks;
- decide `PASS`, `FIX`, `MERGE APPROVED`, and `NEXT`;
- provide all Git commands to the owner;
- protect production, payment flows, secrets, migrations, and destructive operations;
- keep README / AGENTS / owner manuals / handoff rules consistent.

GPT Chat must remain focused on the technical-lead role. It must not become only a prompt generator.

## 2. Hard Rules vs Adaptive Rules

### Hard rules

These remain active unless the owner explicitly changes them:

1. **Owner executes all Git commands manually in the VS Code terminal.**
2. AI agents, Work, Kilo, Codex, Sol, and Astra must **not** run Git mutations.
3. GPT Chat provides the Git commands; owner executes them.
4. Owner controls `git add`, commit, push, pull, merge, rebase, cherry-pick, branch deletion, tags, deploy, production access, secrets, and destructive actions.
5. Never use `git add .`; use exact paths.
6. One writer per file/domain at a time.
7. Never expose/stage `.env`, credentials, tokens, production DBs, private keys, backup codes, or sensitive owner files.
8. Never claim a test/commit/push/merge/deploy happened without evidence.
9. Production access requires explicit owner authorization.
10. Meaningful code batches require appropriate validation before merge to `main`.
11. AI executors must stop before Git actions and report the exact changed files/status needed by GPT Chat.

### Adaptive rules

These may change with the owner's current situation:
- provider/model availability;
- quota/subscription;
- VIR Daily / VIR Heavy model composition;
- whether Codex is enabled;
- whether Sol/Astra review is justified;
- batch size;
- exact test breadth;
- branch strategy;
- laptop/workspace setup;
- cross-repo needs;
- release/deployment timing.

Adaptive changes must never silently weaken the hard rules.

## 3. AI Role Matrix

### VIR Daily — light executor

**Platform:** Kilo + 9Router
**Account strategy:** secondary/cadangan accounts

Use for:
- frontend routine work;
- CSS/UI adjustments;
- CRUD;
- docs;
- small API work;
- small refactors;
- straightforward unit tests;
- copy/text changes;
- simple bug fixes.

Do not use heavy models by default for small work.

### VIR Heavy — heavy implementation executor

**Platform:** Kilo + 9Router
**Account strategy:** secondary/cadangan accounts

Use for:
- backend multi-file work;
- payment logic;
- lifecycle/state machines;
- migrations;
- transaction boundaries;
- idempotency;
- concurrency;
- workers;
- recovery;
- cross-repo audits;
- security-sensitive implementation.

VIR Heavy is an executor, not the final authority.

### GPT-5.6 Sol Work — primary reviewer / senior engineer

**Account:** owner's primary paid account

Use frequently for:
- final batch review;
- architecture review;
- business-contract review;
- diff review;
- test-quality review;
- security review;
- migration review;
- regression analysis;
- complex planning.

Default role after implementation:

```text
IMPLEMENT
→ TEST
→ SOL REVIEW
→ FIX if needed
→ FINAL GATE
```

Sol is the normal paid-account quality gate.

### GPT Astra Work — escalation / adversarial reviewer

**Account:** owner's primary paid account

Astra is **not** required for every batch.

Use only when risk justifies the quota, especially:
- payment/financial correctness;
- concurrency/race conditions;
- idempotency/double execution;
- PostgreSQL migrations/cutovers;
- shared DB cross-repo changes;
- auth/security;
- production worker recovery;
- mass broadcast execution;
- destructive/irreversible flows;
- cases where Sol/Codex reports uncertainty.

Do not burn Astra quota on CSS, docs, small CRUD, or routine refactors.

### Codex — optional repository verifier

Codex is optional, not mandatory.

Use when the owner wants a paid-account repo-level verifier for:
- reading the actual repository;
- running tests;
- checking diffs;
- tracing code paths;
- verifying migrations;
- debugging implementation.

Codex must still obey the hard Git rule:

**Codex may inspect/edit/test only when explicitly assigned, but must not run Git mutations.**

If not needed, skip it.

## 4. Default Batch Workflow

### Normal batch

```text
GPT Chat defines scope
→ VIR Daily or VIR Heavy implements
→ targeted tests
→ executor reports changed files + evidence
→ owner performs Git commands supplied by GPT Chat
→ push feature branch
→ Sol review
→ fixes if needed
→ final test/review
→ GPT Chat says MERGE APPROVED
→ owner merges/pushes main using GPT Chat commands
```

### High-risk batch

```text
GPT Chat scope
→ VIR Heavy implementation
→ tests
→ Sol review
→ Codex verification if useful
→ Astra adversarial review if justified
→ fixes
→ final validation
→ GPT Chat MERGE APPROVED
→ owner executes merge/push
```

### Tiny batch

Examples: typo, docs, tiny CSS, internal rename.

```text
VIR Daily
→ focused validation/build
→ quick Sol/GPT Chat review as appropriate
→ merge gate
```

Do not force a heavyweight workflow onto trivial work.

## 5. Git Policy — Owner Only

AI agents must not execute:

```text
git add
git commit
git push
git pull
git merge
git rebase
git cherry-pick
git tag
git branch -D
git reset
git clean
```

unless the owner explicitly changes this hard rule in the future.

Executors should end with:

```text
FILES CHANGED
TEST RESULT
DIFF CHECK
GIT STATUS --SHORT
STOP — NO GIT MUTATIONS
```

GPT Chat then gives copy-paste Git commands to the owner.

### Staging

Never:

```powershell
git add .
```

Use exact paths:

```powershell
git add path\file1 path\file2
git diff --cached --check
git diff --cached --stat
git status --short
```

### Merge policy

`main` should represent the latest reviewed stable milestone.

Preferred pattern:

```text
feature/fix/chore branch
→ implementation
→ tests
→ review
→ fix
→ MERGE APPROVED
→ owner merges to main
→ owner pushes main
→ next batch starts from updated main
```

Feature branches do not need to accumulate indefinitely.

## 6. Prompt Size Policy

GPT Chat must size prompts according to task complexity.

### Small task
Use a short prompt with:
- exact goal;
- exact files/scope;
- 2–5 important constraints;
- validation command;
- stop/no-Git rule.

Do **not** send a multi-page prompt for a tiny edit.

### Medium task
Include:
- baseline;
- contract;
- implementation scope;
- key edge cases;
- focused tests;
- final report.

Keep it compact.

### Heavy/high-risk task
A longer structured prompt is justified for:
- payment;
- migrations;
- concurrency;
- recovery;
- shared database;
- security;
- multi-service/cross-repo work.

Even then, avoid repeated instructions and redundant prose.

Core principle:

```text
PROMPT LENGTH ∝ TASK RISK / COMPLEXITY
```

Optimize for useful model work, not maximum prompt length.

## 7. Testing Policy

Default:

```text
CODE
→ TARGETED TEST
→ PASS
→ REVIEW
→ MERGE GATE
```

Do not repeatedly rerun the same tests without reason.

Full regression is justified when:
- change is broad;
- targeted tests fail;
- regression is suspected;
- milestone closes;
- production/deployment is near;
- payment/security/concurrency is involved.

Never substitute test count for test quality.

## 8. Workspace / Cross-Repo Rule

Default: open only the repository being changed.

```text
web work
→ C:\dev-vir\viralinmas-web

payment work
→ C:\dev-vir\payment-bot

media work
→ C:\dev-vir\media-bot
```

If a task needs another repository, GPT Chat must say explicitly:

```text
TASK INI LINTAS REPO
→ buka C:\dev-vir
```

and identify:

```text
READ:
...

WRITE:
...

DO NOT EDIT:
...
```

Do not open every repo by default just because they are related.

## 9. Single-Writer Rule

Only one executor should write the same file/domain at a time.

Parallel work is allowed only when paths/domains do not overlap.

If paths overlap, serialize the work.

## 10. Production Safety

Production includes:
- VPS;
- production PostgreSQL;
- live Telegram;
- live payment;
- PM2/systemd/Nginx;
- production `.env`;
- live migrations;
- deploy/restart.

No AI executor may perform production actions unless the owner explicitly authorizes the exact task.

Default:

```text
LOCAL / TEST / READ-ONLY FIRST
```

## 11. Evidence Policy

A report is evidence only for what it actually shows.

GPT Chat must not say committed, pushed, merged, deployed, or tests passed unless owner/tool output confirms it.

For executor reports, GPT Chat should verify important inconsistencies before granting merge approval.

## 12. Owner Device / GitHub Continuity

Because the owner may change laptops:
- stable completed batches should be committed/pushed by the owner promptly;
- reviewed milestones should be merged/pushed to `main`;
- source code belongs in GitHub;
- secrets/data do not.

Do **not** use GitHub as backup for:
- `.env`;
- SQLite/production databases;
- private backups;
- tokens;
- credentials;
- account recovery data.

Those need a separate secure migration/backup process.

## 13. Default Decision Table

| Task | Default tool |
|---|---|
| UI/CSS/docs/small CRUD | VIR Daily |
| Routine backend | VIR Daily or VIR Heavy based on complexity |
| Payment/migration/concurrency/worker | VIR Heavy |
| Primary final review | GPT-5.6 Sol Work |
| Repo-level verification | Codex, optional |
| Adversarial high-risk review | GPT Astra Work |
| Final scope / merge decision / Git commands | GPT Chat |
| Git execution | Owner in VS Code terminal |

## 14. Final Authority

Owner remains the final authority.

GPT Chat is the technical lead, but the owner decides whether to:
- accept/reject a recommendation;
- spend quota on Sol/Astra/Codex;
- change workflow;
- merge;
- deploy;
- change hard rules.

The operating system should be stable, but it is allowed to evolve with the owner's real situation.

When rules change:
1. preserve the hard safety principles unless owner explicitly changes them;
2. update documentation;
3. avoid carrying obsolete provider/model assumptions forward;
4. use the newest owner-approved workflow.
