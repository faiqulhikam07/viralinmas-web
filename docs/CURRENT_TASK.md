# VIRALINMAS Web — Current Task

**Status:** ACTIVE — LOCAL WIP
**Updated:** 2026-09-15

## Current batch

**B09D — Broadcast Lifecycle / Ops**

Local Git evidence at docs normalization start:

| Field | Value |
|---|---|
| Branch | `feat/b09d-broadcast-lifecycle-ops` |
| HEAD | `76905ec` — merge: sync B09C with main checkpoint |
| Upstream | none for current feature branch |
| Source/test WIP | 5 modified files, `+606/-12` at audit time |

## Scope visible in local diff

- Lock broadcast job before cancel-state validation.
- Allow cancellation only while the job is still `planned`.
- Return not-found when a job disappears before lock.
- Count only recipients actually changed from `planned` to `skipped`.
- Preserve recipients already sent/failed/skipped.
- Add API, service, and PostgreSQL lifecycle coverage.

Files already modified before docs normalization:

- `backend/app/api/v1/broadcast_jobs.py`
- `backend/app/services/broadcast_jobs_service.py`
- `backend/tests/test_broadcast_b09b_postgres.py`
- `backend/tests/test_broadcast_dispatch_api.py`
- `backend/tests/test_broadcast_job_operations.py`

## Evidence boundary

- B09C is already in the local main checkpoint through `76905ec`.
- The B09D diff was inspected during the local audit.
- `git diff --check` exited 0 for the tracked diff during that audit.
- No B09D tests were run by docs normalization.
- No commit, push, merge, staging, Telegram live, VPS, or production action was
  performed by docs normalization.

## Next checkpoint

1. Review the B09D service/API contract and row-lock behavior.
2. Run focused cancel lifecycle/API tests.
3. Run the opt-in PostgreSQL test in an isolated environment if required by the
   batch acceptance criteria.
4. Run related broadcast regression proportional to risk.
5. Perform senior final review if this checkpoint may affect production
   broadcast behavior.
6. Update Master Checklist and CHANGELOG only after the evidence level changes.
7. Owner performs path-specific Git checkpoint after PASS.

## Out of scope

- Live broadcast or Telegram delivery.
- Production/VPS access.
- Production migration or deploy.
- Broad broadcast redesign.
- Payment, Media, or Menfess implementation.

## Status recap

### SUDAH

- B09B merged/stable.
- B09C merged into the local main checkpoint and locally verified at its recorded
  test level.
- B09D implementation and test changes exist locally.

### PROSES

- B09D review and validation.

### BELUM

- B09D test evidence for the current local diff.
- Owner Git checkpoint for B09D.
- Production verification/deployment.
