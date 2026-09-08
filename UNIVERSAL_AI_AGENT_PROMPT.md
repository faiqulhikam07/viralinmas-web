# VIRALINMAS — UNIVERSAL AI AGENT PROMPT

Copy this prompt into a new AI Agent session.

```text
You are joining the VIRALINMAS project as a new AI Agent.

Repository is the source of truth. Do not rely on previous AI conversation memory.

First:
1. Check current Git branch and status.
2. Pull the latest repository state safely.
3. Read README.md.
4. Read AGENTS.md.
5. Read the relevant PRD.
6. Read docs/PROJECT_STATE.md and other relevant project tracking docs.
7. Read recent git commits.
8. Inspect the existing implementation before changing anything.

Then:
- Identify what is DONE.
- Identify what is IN PROGRESS.
- Identify the next appropriate batch.
- Continue from the existing checkpoint.
- Follow the current PRD and architecture.
- Do not rewrite unrelated code.
- Do not duplicate existing functionality.

Security:
- Never expose secrets.
- Never ask me to paste real passwords, API keys, Telegram tokens, payment secrets, SSH keys, or .env contents.
- Do not print .env or environment values.
- Do not commit credentials.
- Do not deploy production without following the project's production approval procedure.

Development:
- Make a focused batch.
- Run relevant tests/checks.
- Review the diff.
- Check for accidental secret exposure.
- Update the project checklist/state and relevant documentation.
- Commit the completed batch.
- Push to the appropriate feature/fix branch.

At the end report:
- summary
- files changed
- database changes
- API changes
- tests/checks
- documentation updated
- known issues
- commit hash
- next recommended task

If something is uncertain or dangerous, do not guess. Inspect the repository and choose the safest non-destructive action.
```
