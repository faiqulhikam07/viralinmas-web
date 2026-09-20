# Current Task

**Status:** P14A / PAY-023 DONE / LOCAL VERIFIED — NOT MERGED / NOT PRODUCTION VERIFIED
**Updated:** 2026-09-20

## Latest stable checkpoint

- Branch (verified locally): `chore/payment-production-readiness`.
- HEAD (verified locally): `310a94f` — `docs(project): refresh GPT chat rules`.
- Local `main` and `origin/main` also point to `310a94f`.
- Latest completed major batch: P13 Payment Web development closeout; stable
  implementation checkpoint `7f53ae1`.
- Latest documented automated baseline for that checkpoint: backend
  **1328 passed / 17 skipped**; frontend lint, TypeScript check, and production
  build PASS; automated browser smoke **39/39 PASS**.
- The baseline above is historical checkpoint evidence, not a fresh test run
  for this documentation-only batch.

## Active local candidate

- Task: `P14A / PAY-023 — PAYMENT Broadcast Channel/Group Strict-Green Parity`.
- Branch: `feat/payment-broadcast-channel-group-v1`.
- Base/current HEAD before edits: `ffa7a42` (`docs: normalize VIRALINMAS project documentation`).
- Working tree contains the uncommitted PAY-023 implementation; no commit/push was
  performed by the executor.
- New Web write audiences: `all_users`, `active_members`, `channel_group`.
  Historical `pending`/`package` remain readable, but a fresh legacy planned job
  without `execution_requested_at` is no longer dispatchable.
- Channel/group eligibility is backend-authoritative and shared by discovery,
  planning, and worker: reachable group/supergroup/channel; bot admin/creator;
  invite + promote; channel additionally creator or `can_post_messages`.
- Existing `payment_channels` plus `vip_packages` are discovery sources. They are
  not treated as proof of eligibility and no second registry was introduced.
- Alembic is one linear head: `1e2f3a4b5c6d -> 2f4a6c8e0b1d`.
- Fresh local evidence: targeted broadcast regression **111 passed**; full backend
  **1349 passed / 17 skipped**; frontend lint, `tsc --noEmit`, and production build
  PASS; isolated browser QA desktop/tablet/mobile PASS with no horizontal overflow
  or console error; disposable PostgreSQL 18.4 fresh/old-head/roundtrip/check PASS.

## DONE

- Payment Web development closeout is locally verified and present on
  `main`.
- Canonical product, portfolio, architecture, and decision documents remain
  the durable references for completed work.
- Production, deployment, and live payment/Telegram verification are not
  claimed by this checkpoint.
- PAY-023 implementation and local verification are complete in the working tree;
  the candidate remains unmerged and is not production-verified.

## PROSES

- Owner review and Git decision for the uncommitted PAY-023 candidate.

## BELUM

- Production deployment and production database revision verification:
  **UNVERIFIED / NOT DEPLOYED**.
- Production payment-provider/live callback verification: **UNVERIFIED**;
  no provider is inferred.
- Backup/restore PostgreSQL test that requires its Docker-specific harness was
  not proven by the latest recorded local closeout.
- Portfolio backlog remains in the Master Checklist and is not an active task
  while the project is paused.

## NEXT

- Owner reviews the PAY-023 diff/evidence and decides commit/merge separately.

## Boundaries

- No Git mutation by executor.
- No production, deployment, live Telegram/payment, or production migration.
- No destructive action or secret/private-data access.
