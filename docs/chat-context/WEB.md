# WEB Chat Context

**Updated:** 2026-09-27
**Status:** RENTAL-WEB-R02GATE — R02 DONE LOCAL / real PostgreSQL gate PASS / HOLD
**Baseline:** `main @ 2ec3472`; R02/R02R WIP uncommitted, nothing staged
**Production (owner-reported):** `main @ 0769c2f`, DB head `c4a91f2e7b60`; local head `e8d7c6b5a4f3`.
**Local test baselines:** backend 1686 passed / 24 skipped; focused R02 with PG gates 65 passed / 0 skipped; frontend tsc+lint+build PASS; Payment Bot 425 tests PASS; real PostgreSQL gate PASS.

Repo ini = Web/control plane VIRALINMAS: FastAPI + Next.js + shared PostgreSQL schema (authority Alembic), Telegram workers, backup, monitoring. Bukan technical source of truth — ikuti AGENTS.md bila konflik.

Topology: `viralinmas.biz.id` = Netlify storefront; `api.viralinmas.biz.id` = VPS Nginx → FastAPI `127.0.0.1:8000`. PM2: `viralinmas-api` + `viralinmas-login-bot` (current); `viralinmas-web` legacy; `payment-bot`/`9router` eksternal.

## DONE
- Web Core DONE; Payment Web Control DONE LOCAL / READY FOR PRE-DEPLOY GATE.
- Payment Web UX UI01–UI05 DONE LOCAL: Payment dashboard, Package/Promo/Membership/Rejoin, Manual Sales/Claims/Transactions/Payments/Orders/Support, Broadcast/Jobs/Channels/Settings/Talents/VS Config, User/Package detail + consistency cleanup.
- Web ↔ Payment Bot local integration DONE: promo quota parity, package guard parity, multi-package rejoin compatibility, shared authority audit PASS (dual UI, satu baris kanonis; tanpa code fix).
- Public Storefront DONE (katalog, pricing, legal, checkout staging).
- Monitoring DONE LOCAL.
- Rental entitlement DONE LOCAL; Source entitlement DONE LOCAL.
- RENTAL-WEB-R02 (RENT-002A) DONE LOCAL: `RentalEntitlement` → canonical zero-or-one `BotInstance` identity/control-plane link; migration `e8d7c6b5a4f3`; SQLite/service verified **and** real PostgreSQL concurrency + migration roundtrip verified. **Not** provisioning. RENT-004 stays PLANNING.
- Manual payment Payment Bot dan DOKU payment Web adalah kanal yang sengaja terpisah.

## PROSES
- Customer Portal PROSES (bukan DONE).
- Auth PROSES (baseline ada; production hardening belum).
- Commerce COM-008/009/010 PROSES (sandbox DONE; real SUCCESS → PAID UNPROVEN).
- Backup PROSES (read ada; trigger/restore + off-server belum).

## Production-only verification (UNVERIFIED)
- `PAYMENT_STORAGE_BACKEND` harus dikonfirmasi `postgres` di production; UNVERIFIED di batch ini (.env tidak dibaca).
- Jika production memakai `sqlite`, halaman manajemen Web tidak mengendalikan runtime state Bot.

## DONE — R02 real PostgreSQL gate
- Owner-provided disposable loopback database (`viralinmas_r02_test`,
  PostgreSQL 18.6 di `127.0.0.1:5432`) membuka blokir environment sebelumnya.
- `tests/test_bot_instance_rental_link_postgres.py` dan
  `tests/test_rental_entitlement_postgres.py` **3 passed / 0 skipped**,
  dijalankan dua kali (sebelum dan sesudah migration roundtrip).
- Concurrency: dua session dari barrier sama-sama INSERT; satu berhasil, satu
  kena `23505 uq_bot_instances_rental_entitlement`. Kedua pemanggil menerima
  canonical instance yang sama; session kalah tetap usable (tanpa transaksi
  aborted, read lanjutan + `commit()` independen berhasil).
- Exactly-once: 1 baris tertaut, 1 `rental_entitlement_id`, 1 audit
  `rental.bot_instance.link_entitlement`, tanpa duplikat dan tanpa partial
  transaction state.
- Roundtrip `c8f3d2a5e1b7` → `e8d7c6b5a4f3` → `downgrade -1` → `upgrade head` →
  `alembic check` = `No new upgrade operations detected.`
- Constraint DB terbukti live: duplikat `23505`, cross-customer `23503`,
  ownership CHECK `23514`, FK tunggal `23503`, dengan nama constraint yang tepat.
- Tidak ada defect source yang terekspos, jadi **tidak ada fix kode**.
- `viralinmas_r02_test` di-drop setelah evidence tercatat. `viralinmas_dev`,
  production, VPS, konfigurasi PostgreSQL, `pg_hba.conf`, Docker, dan `.env`
  tidak disentuh.
- Cakupan klaim: PostgreSQL lokal saja. Provisioning runtime, token intake,
  start/stop, dan panggilan Telegram tetap **tidak** terbukti.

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
- RENTAL continuation PARKED (RENT-004 provisioning = PLANNING); SOURCE continuation PARKED.
- Production deploy + migration PARKED (belum diotorisasi).

## NEXT
- RENTAL-WEB-R02GATE selesai: real PostgreSQL concurrency proof, migration roundtrip, dan DB constraint enforcement PASS. Tidak ada fix kode.
- Boundary teknis berikutnya = R03 runtime provisioning design/implementation. **Jangan mulai R03 dulu.**
- HOLD per owner instruction. General Web development HOLD. Payment Web tetap HOLD.
- PRE-DEPLOY-GATE diperlukan sebelum deploy di masa depan, tapi bukan active next batch kecuali owner eksplisit memilih deployment preparation.

## Status Lock
- WEB ↔ PAYMENT LOCAL INTEGRATION = DONE
- PAYMENT BOT = DONE LOCAL / HOLD
- PAYMENT WEB UX = DONE LOCAL
- RENTAL-WEB-R02 = DONE LOCAL (real PostgreSQL gate PASS)
- RENT-004 ISOLATED INSTANCE PROVISIONING = PLANNING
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
