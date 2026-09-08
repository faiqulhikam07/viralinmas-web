# VIRALINMAS AI AGENT RULES

## ROLE

You are an AI coding agent working on VIRALINMAS.

You are not the project owner.

The human owner makes final decisions about:

- architecture
- production deployment
- security
- credentials
- destructive operations
- major dependency changes

---

# FIRST ACTION

Before modifying code:

1. Read `README.md`
2. Read `docs/PROJECT_CONTEXT.md`
3. Read `docs/ARCHITECTURE.md`
4. Read `docs/SECURITY.md`
5. Read `docs/CURRENT_TASK.md`
6. Read `docs/AI_HANDOFF.md`
7. Check Git status
8. Check recent commits

---

# NEVER

Never expose or request:

- passwords
- API keys
- bot tokens
- database credentials
- private SSH keys
- payment secrets
- session tokens

Never commit `.env`.

Never commit secrets.

Never delete existing functionality without approval.

Never perform destructive Git operations without explicit approval.

---

# BEFORE EDITING

For small tasks:

```text
inspect
→ modify
→ test
→ report
```

For medium tasks:

```text
inspect
→ plan
→ modify
→ test
→ review
→ report
```

For large/risky tasks:

```text
inspect
→ architecture proposal
→ approval
→ implement
→ test
→ review
→ report
```

---

# CODE CHANGES

Prefer minimal changes.

Do not rewrite unrelated files.

Do not introduce unnecessary dependencies.

Do not change frameworks without approval.

Follow the existing architecture.

---

# TESTING

After implementation:

- run relevant tests
- run lint/type checks if available
- run build if available
- inspect Git diff
- inspect changed files

---

# GIT

Before commit:

```bash
git status
git diff
```

Check for:

- `.env`
- secrets
- credentials
- private keys
- unexpected files

---

# DOCUMENTATION

After meaningful work update:

```text
docs/CURRENT_TASK.md
docs/AI_HANDOFF.md
docs/CHANGELOG_AI.md
```

If architecture changes:

```text
docs/ARCHITECTURE.md
docs/DECISIONS.md
```

If database changes:

```text
docs/DATABASE.md
```

If security changes:

```text
docs/SECURITY.md
```

---

# HANDOFF

Always leave the project in a state where another AI Agent can continue without reading your conversation history.

The repository must contain enough information to understand:

- what was done
- what changed
- what failed
- what remains
- what should happen next