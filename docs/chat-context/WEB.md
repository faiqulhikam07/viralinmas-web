# WEB Chat Context

**Updated:** 2026-09-27
**Status:** PAYMENT-UX-CLOSEOUT02 — PAYMENT WEB UX UI01–UI05 DONE LOCAL / FINAL QA PASS / HOLD
**Baseline:** `main @ 2bb40ea`
**Production (owner-reported):** `main @ 0769c2f`, DB head `c4a91f2e7b60`; local head `c8f3d2a5e1b7`.
**Local test baselines:** backend 1660 passed / 23 skipped; frontend tsc+lint+build PASS; Payment Bot 425 tests PASS.

Repo ini = Web/control plane VIRALINMAS: FastAPI + Next.js + shared PostgreSQL schema (authority Alembic), Telegram workers, backup, monitoring. Bukan technical source of truth — ikuti AGENTS.md bila konflik.

Topology: `viralinmas.biz.id` = Netlify storefront; `api.viralinmas.biz.id` = VPS Nginx → FastAPI `127.0.0.1:8000`. PM2: `viralinmas-api` + `viralinmas-login-bot` (current); `viralinmas-web` legacy; `payment-bot`/`9router` eksternal.

## DONE
- Web Core DONE; Payment Web Control DONE LOCAL / READY FOR PRE-DEPLOY GATE.
- Payment Web UX UI01–UI05 DONE LOCAL: Payment dashboard, Package/Promo/Membership/Rejoin, Manual Sales/Claims/Transactions/Payments/Orders/Support, Broadcast/Jobs/Channels/Settings/Talents/VS Config, User/Package detail + consistency cleanup.
- Web ↔ Payment Bot local integration DONE: promo quota parity, package guard parity, multi-package rejoin compatibility, shared authority audit PASS (dual UI, satu baris kanonis; tanpa code fix).
- Public Storefront DONE (katalog, pricing, legal, checkout staging).
- Monitoring DONE LOCAL.
- Rental entitlement DONE LOCAL; Source entitlement DONE LOCAL.
- Manual payment Payment Bot dan DOKU payment Web adalah kanal yang sengaja terpisah.

## PROSES
- Customer Portal PROSES (bukan DONE).
- Auth PROSES (baseline ada; production hardening belum).
- Commerce COM-008/009/010 PROSES (sandbox DONE; real SUCCESS → PAID UNPROVEN).
- Backup PROSES (read ada; trigger/restore + off-server belum).

## Production-only verification (UNVERIFIED)
- `PAYMENT_STORAGE_BACKEND` harus dikonfirmasi `postgres` di production; UNVERIFIED di batch ini (.env tidak dibaca).
- Jika production memakai `sqlite`, halaman manajemen Web tidak mengendalikan runtime state Bot.

## Final QA Baseline (Payment Web UX)
PASS — PAYMENT UX READY TO CLOSE
- 90/90 fresh-load cases
- 84 client-side navigations
- 1440 / 1024 / 390 viewports
- dark + light themes
- no body horizontal overflow
- internal table scrolling verified
- sidebar reset: NO
- white flash: NO
- shell teardown: NO
- JS exceptions: 0
- hydration errors: 0

Coverage limitation: detail routes with no DEV records were not runtime-tested.

## PARKED
- MEDIA → WEB PARKED; MENFESS → WEB PARKED (bot belum siap).
- RENTAL continuation PARKED; SOURCE continuation PARKED.
- Production deploy + migration PARKED (belum diotorisasi).

## NEXT
- HOLD per owner instruction. General Web development HOLD.
- Payment Bot UX design = NEXT PHASE (tanpa fungsionalitas baru).
- PRE-DEPLOY-GATE diperlukan sebelum deploy di masa depan, tapi bukan active next batch kecuali owner eksplisit memilih deployment preparation.

## Status Lock
- WEB ↔ PAYMENT LOCAL INTEGRATION = DONE
- PAYMENT BOT = DONE LOCAL / HOLD
- PAYMENT WEB UX = DONE LOCAL
- NEW PAYMENT FEATURES = HOLD
- GENERAL WEB DEVELOPMENT = HOLD

Production verification remains separate. Do not claim production UX/runtime validation.

## Boundaries
- No deploy/VPS/SSH, no prod DB/migration, no live Telegram, no real payment, no secret read, no Git mutation, no Payment/Media/Menfess modification.

## Canonical docs
- Task aktif: `docs/CURRENT_TASK.md`
- Portfolio: `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`
- Arah produk: `docs/prd/VIRALINMAS_MASTER_PRD.md`
- Setup: `docs/tools-owner/START_HERE.md`
- Aturan AI: `docs/tools-owner/AI_OPERATING_RULES.md`
- Keputusan: `docs/project/DECISIONS.md`
