# Current Task

**Status:** P14A / PAY-023 DONE / MERGED / STABLE ON MAIN @ `99fb560` /
LOCAL VERIFIED / NOT PRODUCTION VERIFIED
**Updated:** 2026-09-20

## Latest stable checkpoint

- Branch closeout (verified locally): `docs/pay023-merge-closeout`.
- HEAD (verified locally): `99fb560` — `feat(payment): add strict-green channel
  group broadcast`.
- Local `main` and `origin/main` point to `99fb560`.
- Latest completed major batch: P14A / PAY-023 Payment Broadcast
  Channel/Group Strict-Green Parity.
- Latest documented automated baseline: targeted **111 passed**; full backend
  **1349 passed / 17 skipped**; frontend lint, TypeScript check, and production
  build PASS; browser QA desktop/tablet/mobile PASS; disposable PostgreSQL 18.4
  fresh/old-head migration proof PASS.
- The baseline above is historical checkpoint evidence, not a fresh test run
  for this documentation-only batch.

## Latest PAY-023 checkpoint

- Task: `P14A / PAY-023 — PAYMENT Broadcast Channel/Group Strict-Green Parity`.
- PAY-023 is merged and stable on `main` at `99fb560`.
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

- NONE. PAY-023 merge closeout documentation is complete.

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
- Worker Topology diputuskan dengan merekomendasikan penambahan workers ke `ecosystem.config.js`.
- Security classification: CSRF/CORS/Session/RBAC diverifikasi PASS, dengan Nginx rate-limiting di-classify FIXABLE LOCAL / BLOCKED OWNER POLICY.

## NEXT

- P14 — Payment WEB Production Readiness Preparation (LOCAL PREPARATION VERIFIED).

## Boundaries

- No Git mutation by executor.
- No production, deployment, live Telegram/payment, or production migration.
- No destructive action or secret/private-data access.
