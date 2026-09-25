# WEB Chat Context

**Updated:** 2026-09-26
**Status:** WEB-DOCS-01 — Documentation Reconciliation (current)
**Baseline:** `main @ 38bedef`
**Production (owner-reported):** `main @ 0769c2f`, DB head `c4a91f2e7b60`; local head `c8f3d2a5e1b7`.

Repo ini = Web/control plane VIRALINMAS: FastAPI + Next.js + shared PostgreSQL schema (authority Alembic), Telegram workers, backup, monitoring. Bukan technical source of truth — ikuti AGENTS.md bila konflik.

Topology: `viralinmas.biz.id` = Netlify storefront; `api.viralinmas.biz.id` = VPS Nginx → FastAPI `127.0.0.1:8000`. PM2: `viralinmas-api` + `viralinmas-login-bot` (current); `viralinmas-web` legacy; `payment-bot`/`9router` eksternal.

## DONE
- Web Core DONE; Payment Web DONE LOCAL / READY FOR PRE-DEPLOY GATE.
- Public Storefront DONE (katalog, pricing, legal, checkout staging).
- Monitoring DONE LOCAL.
- Rental entitlement DONE LOCAL; Source entitlement DONE LOCAL.

## PROSES
- Customer Portal PROSES (bukan DONE).
- Auth PROSES (baseline ada; production hardening belum).
- Commerce COM-008/009/010 PROSES (sandbox DONE; real SUCCESS → PAID UNPROVEN).
- Backup PROSES (read ada; trigger/restore + off-server belum).

## PARKED
- MEDIA → WEB PARKED; MENFESS → WEB PARKED (bot belum siap).
- RENTAL continuation PARKED; SOURCE continuation PARKED.
- Production deploy + migration PARKED (belum diotorisasi).

## NEXT
- HOLD / await owner setelah Payment Bot UX/UI audit dan documentation checkpoint.
- PRE-DEPLOY-GATE diperlukan sebelum deploy di masa depan, tapi bukan active next batch kecuali owner eksplisit memilih deployment preparation.

## Boundaries
- No deploy/VPS/SSH, no prod DB/migration, no live Telegram, no real payment, no secret read, no Git mutation, no Payment/Media/Menfess modification.

## Canonical docs
- Task aktif: `docs/CURRENT_TASK.md`
- Portfolio: `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`
- Arah produk: `docs/prd/VIRALINMAS_MASTER_PRD.md`
- Setup: `docs/tools-owner/START_HERE.md`
- Aturan AI: `docs/tools-owner/AI_OPERATING_RULES.md`
- Keputusan: `docs/project/DECISIONS.md`
