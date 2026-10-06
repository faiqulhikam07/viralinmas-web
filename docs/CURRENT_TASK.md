# WEB — TASK LEDGER

**Repo state:** NO ACTIVE TASK  
**Updated:** 2026-10-06

Repo: faiqulhikam07/viralinmas-web

## Rule

- BELUM = task resmi yang boleh dikerjakan.
- PARKIR = jangan dikerjakan.
- DONE = implementation + required automated test + merge/push main selesai.
- Manual OWNER/staging test tidak menahan task di BELUM. Same-scope finding membuka Task ID yang sama; requirement baru memakai task baru.
- Task ID WEB memakai VIR-WEB-### dan harus sama di Notion + GitHub.
- “Selesaikan yang belum” = kerjakan semua BELUM WEB satu per satu.

## BELUM

**NO ACTIVE TASK.**

## PARKIR

- VIR-WEB-002 — Payment Gateway Web — seluruh KlikQRIS/DOKU/provider credential, live webhook, dan real-provider E2E diparkir OWNER.
- VIR-WEB-003 — Rental payment flow
- VIR-WEB-004 — Source Sale payment flow
- VIR-WEB-005 — Rental R03 continuation
- VIR-WEB-006 — MEDIA/MENFESS integration continuation

Semua tetap deferred sampai OWNER membuka kembali scope terkait.

## DONE

- VIR-WEB-001 — Auth/Security AUTH-003–AUTH-011
- VIR-WEB-007 — Customer Portal Phase 1: Dashboard + Order/Payment History
  - /app dashboard customer, recent orders/payments, dan empty state selesai.
  - order/payment list-detail customer selesai dengan ownership backend existing dan field customer-safe.
  - CI branch final: backend 1907 passed / 25 skipped; Alembic head/check PASS; frontend lint/build PASS; deployment-config checks PASS.
  - Browser QA dan git diff --check tidak dijalankan pada executor ini, jadi tidak diklaim PASS.

Implementation/test/merge evidence tetap tersedia di source, tests, Git history, CI, CHANGELOG, dan canonical project docs.

## Sync & VPS

VIR-WEB-007 sudah dibackfill ke Notion sebagai DONE untuk memulihkan mapping Task ID. Semua task baru wajib sinkron Notion ↔ GitHub di awal dan akhir.

WEB memakai referensi desainnya sendiri di docs/design/DESIGN.md. VIRALINMAS_UI_UX_REFERENCE.md adalah referensi shared untuk bot Telegram PAYMENT/MEDIA/MENFESS/POSTX, bukan authority desain WEB.

Agent tidak mengoperasikan VPS. GPT Chat menyiapkan command block sesuai VPS rules/state; OWNER menjalankan dan mengirim output kembali. Tidak ada production/provider/live mutation tanpa izin OWNER eksplisit.
