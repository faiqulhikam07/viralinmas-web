# WEB Chat Context

**Updated:** 2026-09-20
**Status:** DONE (P14 / PAY-023 Merge Completed)

## Purpose

Continuity ringkas untuk VIRALINMAS Web/control plane. File ini bukan technical
source of truth.

## Latest verified local checkpoint

- Repository: `C:\dev-vir\viralinmas-web`.
- Stable branch: `main` @ `d67fe15`.
- P14 merged: main @ `0eafcd0` (fast-forward from `chore/payment-production-readiness-v2` @ `f37f172`).
- Base checkpoint: `41c8a7b`.
- Latest documented baseline before final security hardening: backend 1362
  passed / 17 skipped; frontend lint/type/build PASS; browser QA PASS;
  disposable PostgreSQL PASS.
- Production and deployment remain NOT VERIFIED / NOT DEPLOYED.

## P14 local preparation checkpoint

- PAY-023 remains merged and stable on main at `99fb560`.
- Final security hardening covers exact CSRF origins, real auth cookie behavior,
  bounded/thread-safe login rate limiting, and deploy ordering regression.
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

- Active task: WEB — Bot Integration Contract V1.
- Payment = reference integration STAGE 4.
- Media/Menfess = bot maturation first (PRD final + migration readiness).
- Web integration waits for each bot's migration readiness.
- Rental/source sale remain PLANNING.
- Latest stable: main @ d67fe15.
