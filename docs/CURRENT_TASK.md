# CURRENT TASK

DOMAIN: WEB
STATUS: DOCUMENTATION RECONCILIATION
TASK: WEB-DOCS-01
Updated: 2026-09-26
Baseline: `main @ 38bedef`, worktree clean at task start.

WEB-AUDIT-01 selesai. Prioritas sekarang: dokumentasi harian sederhana.
Historical evidence ada di CHANGELOG, `docs/audits/`, checklist, dan Git history.

## DONE
- Web Core: arsitektur, security baseline, ops, single Alembic head `c8f3d2a5e1b7`.
- Payment Web: DONE LOCAL / READY FOR PRE-DEPLOY GATE (bukan production verified).
- Public Storefront: katalog, pricing, legal, checkout staging, split storefront contract.
- Monitoring: DONE LOCAL (read/health/alerts; Monitor Bot v1 local).
- Rental commercial entitlement: DONE LOCAL (`c8f3d2a5e1b7`).
- Source purchase/delivery entitlement: DONE LOCAL (`b7e2c1a4d9f0`).

## PROSES
- Customer Portal: shell + read APIs + Telegram login ada; belum DONE.
- Auth: baseline DEV/OWNER/ADMIN + customer Telegram auth ada; production hardening belum lengkap.
- Commerce COM-008/009/010: DOKU sandbox + webhook + checkout ada; real SUCCESS → webhook → PAID belum terbukti.
- Backup: read API OWNER-only ada; trigger/restore dan off-server/cloud belum lengkap.

## BELUM
- Real DOKU SUCCESS → verified webhook → canonical PAID (end-to-end proof).
- Pre-deploy gate: fresh `/health` + `alembic check` + disposable PG rehearsal + full `pytest` + `lint/tsc/build`.
- Storage adapter SOURCE; provisioning nyata RENTAL; refund/revocation lifecycle.

## PARKED
- MEDIA → WEB integration PARKED (bot belum siap).
- MENFESS → WEB integration PARKED (bot belum siap).
- RENTAL continuation/provisioning PARKED.
- SOURCE continuation/storage implementation PARKED.
- Production deploy PARKED (belum diotorisasi).
- Production migration PARKED (belum diotorisasi; local `c8f3d2a5e1b7` vs reported prod `c4a91f2e7b60`).
- Payment Bot UX/UI re-audit oleh owner di luar repo ini; jangan anggap UX final.

## NEXT
- HOLD / await owner setelah Payment Bot UX/UI audit dan documentation checkpoint.
- PRE-DEPLOY-GATE diperlukan sebelum deploy di masa depan, tapi bukan active next batch kecuali owner eksplisit memilih deployment preparation.
