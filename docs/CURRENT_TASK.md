# CURRENT TASK

DOMAIN: WEB
STATUS: HOLD — WEB ↔ PAYMENT BOT LOCAL INTEGRATION DONE
TASK: PAYMENT-WEB-CLOSEOUT01
Updated: 2026-09-26
Baseline: `main @ 2dc8f44`, worktree clean at closeout.

WEB ↔ PAYMENT BOT LOCAL INTEGRATION = DONE.

## DONE — Web ↔ Payment Bot batches (merged)

- Promo quota parity (`e2c342b`): promo/manual/support/rejoin memiliki Web parity.
- Package guard parity tests (`e2c342b`): fuzzy matching dihapus dari financial/access finalization; retire/reactivate V1; hard delete disabled.
- Multi-package rejoin compatibility (`2dc8f44`): Web mendukung Bot rejoin contract (selected/owner-selected/eligible packages, final-row semantics, idempotency).
- Shared authority audit PASS: satu baris kanonis `payment_settings`, dual UI untuk `maintenance_mode`, `payment_bot_admins` sebagai baris bersama Bot-admin / Web-Talent, `payment_vs_configs` sebagai konfigurasi bersama. Dual UI bukan double source of truth. Tidak ada code fix.

## DONE — lainnya (tidak berubah)

- Web Core: arsitektur, security baseline, ops, single Alembic head `c8f3d2a5e1b7`.
- Payment Web: DONE LOCAL / READY FOR PRE-DEPLOY GATE (bukan production verified).
- Public Storefront: katalog, pricing, legal, checkout staging, split storefront contract.
- Monitoring: DONE LOCAL (read/health/alerts; Monitor Bot v1 local).
- Rental commercial entitlement: DONE LOCAL (`c8f3d2a5e1b7`).
- Source purchase/delivery entitlement: DONE LOCAL (`b7e2c1a4d9f0`).

## Verified local baselines (latest)

- Backend: **1660 passed, 23 skipped** (`python -m pytest -q`).
- Frontend: **tsc PASS, lint PASS, build PASS**.
- Payment Bot: **425 tests PASS**.

## Payment channel contract

- Manual payment Payment Bot dan DOKU payment Web adalah kanal yang sengaja terpisah.
- Web dan Payment production memakai satu PostgreSQL contract (mode shared).

## PROSES

- Customer Portal: shell + read APIs + Telegram login ada; belum DONE.
- Auth: baseline DEV/OWNER/ADMIN + customer Telegram auth ada; production hardening belum lengkap.
- Commerce COM-008/009/010: DOKU sandbox + webhook + checkout ada; real SUCCESS → webhook → PAID belum terbukti.
- Backup: read API OWNER-only ada; trigger/restore dan off-server/cloud belum lengkap.

## Production-only verification (UNVERIFIED, bukan blocker lokal)

- `PAYMENT_STORAGE_BACKEND` harus dikonfirmasi `postgres` di production.
- Jika production memakai `sqlite`, halaman manajemen Web tidak mengendalikan runtime state Bot.

## PARKED

- MEDIA → WEB integration PARKED (bot belum siap).
- MENFESS → WEB integration PARKED (bot belum siap).
- RENTAL continuation/provisioning PARKED.
- SOURCE continuation/storage implementation PARKED.
- Production deploy PARKED (belum diotorisasi).
- Production migration PARKED (belum diotorisasi; local `c8f3d2a5e1b7` vs reported prod `c4a91f2e7b60`).
- Payment Bot UX/UI re-audit oleh owner di luar repo ini; jangan anggap UX final.

## NEXT

- HOLD per owner instruction. General Web development HOLD.
- Payment Bot UX design = NEXT PHASE (tanpa fungsionalitas baru): menu hierarchy, purchase flow clarity, payment instructions, proof submission flow, status/feedback messages, membership/access/rejoin presentation untuk user; owner dashboard/menu hierarchy, orders/inbox, package/settings/admin-Talent-VCS presentation, information density, wording/confirmation patterns untuk owner.
- PRE-DEPLOY-GATE diperlukan sebelum deploy di masa depan, tapi bukan active next batch kecuali owner eksplisit memilih deployment preparation.
