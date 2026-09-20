# Current Task

**Status:** PROSES — WEB — Bot Integration Contract V1
**Updated:** 2026-09-20

## Latest stable checkpoint

- Branch (verified locally): `main`.
- HEAD (verified locally): `d67fe15`.
- Base stable checkpoint: `0eafcd0`.
- Previous documented baseline: targeted 111; full backend 1362 passed / 17 skipped; frontend lint/TypeScript/build PASS; browser QA PASS; disposable PostgreSQL PASS.
- The baseline above is historical checkpoint evidence, not a fresh test run for this documentation-only batch.

## Active task: WEB — Bot Integration Contract V1

- Task: Create generic bot integration contract for future Media/Menfess Web integration.
- Contract file: `docs/architecture/BOT_INTEGRATION_CONTRACT_V1.md`.
- Scope: architecture contract only — no runtime/source implementation.
- Integration stages defined: STAGE 0–4.
- Payment = STAGE 4 reference implementation.
- Media/Menfess = STAGE 0 (bot maturation first, PRD + migration readiness pending).
- Rental/source sale = PLANNING (not active).
- Acceptance criteria:
  - Generic integration stages defined.
  - Setting/data classification defined (WEB-SHARED / WEB-CONTROLLED / MONITOR-ONLY / BOT-LOCAL / SECRET).
  - Authority rules defined.
  - Secret boundary defined.
  - Media/Menfess correctly remain NOT READY.
  - No runtime/source implementation.

## DONE

- P14 / PAY-023 merge completed; present on main @ 0eafcd0.
- Owner portfolio status simplified (DONE / PROSES / PLANNING).
- Owner portfolio overview table created in VIRALINMAS_MASTER_CHECKLIST.md.
- Payment Web control plane broadly DONE.

## PROSES

- WEB — Bot Integration Contract V1 (this task).
- Contract file created; awaiting owner/TL review.

## NEXT

- Contract V1 ready for owner/TL review.
- After review, owner determines MEDIA/MENFESS migration readiness schedule.
- Do not invent P15 or next production batch without explicit owner instruction.
