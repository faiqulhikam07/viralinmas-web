# VIRALINMAS — Changelog

This changelog records stable/merged milestones only. Active work belongs in
`docs/CURRENT_TASK.md`; portfolio status belongs in the Master Checklist.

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
