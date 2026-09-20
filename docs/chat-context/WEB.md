# WEB Chat Context

**Updated:** 2026-09-20
**Status:** P14A / PAY-023 DONE / MERGED / STABLE ON MAIN @ `99fb560` /
LOCAL VERIFIED / NOT PRODUCTION VERIFIED

## Purpose

Continuity ringkas untuk VIRALINMAS Web/control plane. File ini bukan technical
source of truth.

## Latest verified local checkpoint

- Repository: `C:\dev-vir\viralinmas-web`.
- Stable branch: `main`.
- Stable HEAD: `99fb560`; local `main` and `origin/main` point to the same commit.
- Current closeout branch: `docs/pay023-merge-closeout`.
- Latest completed major batch: P14A / PAY-023 Payment Broadcast
  Channel/Group Strict-Green Parity.
- Latest documented baseline: targeted 111 passed; full backend 1349 passed /
  17 skipped; frontend lint/type/build PASS; browser QA desktop/tablet/mobile
  PASS; disposable PostgreSQL 18.4 fresh/old-head migration proof PASS.
- Production and deployment remain NOT VERIFIED / NOT DEPLOYED.

## PAY-023 merged checkpoint

- PAY-023 is merged and stable on main at `99fb560`.
- Web Broadcast now supports OWNER-only `channel_group` planning using the existing
  Payment Bot sender and strict-green verification shared by discovery, planning,
  and every worker attempt/retry.
- Target storage supports exactly one `user` or `chat`, immutable JSON snapshot,
  per-job uniqueness, and target-set fingerprinting. Migration head is
  `2f4a6c8e0b1d`, linear from `1e2f3a4b5c6d`.
- Evidence: 111 targeted; full backend 1349/17; frontend lint/tsc/build PASS;
  disposable PG18 fresh + old-head + downgrade/upgrade proof PASS; isolated
  desktop/tablet/mobile browser QA PASS. No live Telegram or production access.

## Authority

Use owner instruction → actual Git state → source/tests → `docs/CURRENT_TASK.md`
→ canonical PRD/Checklist/Architecture/Decisions. This file only helps
continuity; refresh dynamic facts from the repo.

## Next

P14 — Payment WEB Production Readiness Preparation. Deployment and production
verification remain separate. P14 local audit fixed the backup/restore test's
unnecessary Docker default; disposable PostgreSQL 18.4 proof passed, while
production backup, provider, deployment, and migration verification remain
unverified.
