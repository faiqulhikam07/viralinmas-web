# VIRALINMAS — Changelog

This changelog records stable/merged milestones only. Active work belongs in
`docs/CURRENT_TASK.md`; portfolio status belongs in the Master Checklist.

## 2026-09-15

### Web — B09D Broadcast Lifecycle / Ops

- Implementation commit `c7c2d32`; stable main checkpoint `58a1717`. Merged
  into main via fast-forward and pushed (`origin/main` VERIFIED); no merge
  commit.
- Hardened broadcast cancel lifecycle with row locking: cancellation allowed
  only while `planned`, not-found on disappeared job, and recipient counts
  reflect only actual `planned` → `skipped` transitions, preserving already
  sent/failed/skipped recipients.
- Preserved owner dispatch lifecycle and idempotency behavior.
- Added API, service, and real PostgreSQL lifecycle coverage.
- Recorded evidence: 35 targeted and 180 broadcast regression tests passed
  (8 skipped); 2 real PostgreSQL lifecycle tests passed (25 deselected) with
  pytest exit code 0; senior final review PASS.
- Telegram live, production, and deployment were not claimed.

## 2026-09-14

### Web — B09C Broadcast Delivery Parity

- Merged into the local main checkpoint through commit `76905ec`; implementation
  commit `bc817dd`.
- Added deterministic HTML-safe splitting and fail-closed Telegram validation.
- Preserved attributed/nested tags and atomic entities across message parts.
- Oversized media captions move to follow-up text without duplicate buttons.
- Recorded evidence: 42 focused, 102 related subset, 804 backend tests with 9
  skips; frontend type/lint/build checks passed.
- Telegram live, production, and deployment were not claimed.

### Web — B09B Broadcast Audience Parity

- Stable implementation commit `5f26bac`.
- Added pending/package audience behavior, package invariant, idempotency and
  PostgreSQL race hardening, plus blocklist retry safety.
- Recorded final senior/adversarial review gates passed.

### Owner development documentation

- Stable documentation checkpoint `3166400` established fresh-PC/warnet setup,
  VS Code profile guidance, Settings Sync safety, and the initial 9Router model.
- Current infrastructure topology is now maintained separately in
  `docs/workspace/INFRASTRUCTURE_CURRENT.md`.

## Earlier stable milestones

- FastAPI + Next.js control plane and shared PostgreSQL schema foundation.
- Payment transaction decision, worker/finalizer, recovery, promo, manual sale,
  support, membership, and broadcast foundations at their recorded verification
  levels.
- Deployment preflight, backup-before-migration, Nginx/TLS, PM2, and readiness
  tooling.

## Rules

- Do not place local-only or untested work here.
- Do not copy CURRENT_TASK status into the changelog.
- Do not claim staging/production without direct evidence.
- Never include secrets, private IDs, or production data.
