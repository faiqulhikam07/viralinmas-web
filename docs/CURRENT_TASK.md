# Current Task

**Status:** P14 — LOCAL PREPARATION VERIFIED / MERGE PENDING /
PRODUCTION NOT VERIFIED / NOT DEPLOYED
**Updated:** 2026-09-20

## Latest stable checkpoint

- Branch (verified locally): `chore/payment-production-readiness-v2`.
- HEAD (verified locally): `f37f172` — `chore(payment): checkpoint P14
  production readiness`.
- Base stable checkpoint: `41c8a7b`.
- Latest completed major batch: P14 security hardening and local production
  preparation.
- Previous documented baseline: targeted 111; full backend **1362 passed /
  17 skipped**; frontend lint/TypeScript/build PASS; browser QA PASS; disposable
  PostgreSQL PASS.
- The baseline above is historical checkpoint evidence, not a fresh test run
  for this documentation-only batch.

## P14 checkpoint

- Task: `P14A / PAY-023 — PAYMENT Broadcast Channel/Group Strict-Green Parity`.
- PAY-023 remains merged/stable on main at `99fb560`.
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
- PAY-023 implementation and local verification are complete and merged; it is
  not production-verified.

## PROSES

- Final security hardening and local closeout; owner merge decision pending.

## P14 READINESS SNAPSHOT

- P14 audit dilakukan pada branch `chore/payment-production-readiness-v2`
  berbasis `41c8a7b` tanpa production access.
- Backup/restore portability blocker diperbaiki pada gated PostgreSQL harness:
  local `pg_dump`/`pg_restore` sekarang default; Docker tetap opt-in melalui
  `OPS_RESTORE_CONTAINER` atau `OPS_RESTORE_PG_RESTORE_BIN`.
- Disposable PostgreSQL 18.4 proof: backup/restore **3 passed**; unit/guard
  backup regression **78 passed**.
- Deployment runbook kini memisahkan owner authorization, backup/revision
  inspection, migration ordering, process map, health, dan rollback.
- Browser QA isolated verification pass untuk OWNER and ADMIN routing.
- Currently configured PM2 processes remain API, frontend, and payment-bot only.
  Additional workers are recommendations requiring owner authorization, not active
  production processes.
- Security hardening in this batch covers exact CSRF origin matching, real auth
  cookie coverage, bounded/thread-safe in-process login limiting, and deploy
  script static ordering regression.

## NEXT

- P14 — Payment WEB Production Readiness Preparation. Merge is pending; production
  remains NOT VERIFIED / NOT DEPLOYED.

## Boundaries

- No Git mutation by executor.
- No production, deployment, live Telegram/payment, or production migration.
- No destructive action or secret/private-data access.
