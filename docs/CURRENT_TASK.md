# WEB — TASK LEDGER

**Repo state:** NO ACTIVE TASK  
**Updated:** 2026-10-06

Repo: `faiqulhikam07/viralinmas-web`

## Rule

- `BELUM` = task resmi yang boleh dikerjakan.
- `PARKIR` = jangan dikerjakan.
- `DONE` = implementation + required automated test + merge/push `main` selesai.
- Manual OWNER/staging test tidak menahan task di BELUM. Same-scope finding membuka Task ID yang sama; requirement baru memakai task baru.
- Task ID WEB memakai `VIR-WEB-###` dan harus sama saat nanti dicerminkan ke dashboard OWNER.
- “Selesaikan yang belum” = kerjakan semua BELUM WEB satu per satu.

## BELUM

**NO ACTIVE TASK.**

## PARKIR

- `VIR-WEB-002` — Payment Gateway Web — seluruh KlikQRIS/DOKU/provider credential, live webhook, dan real-provider E2E diparkir OWNER.
- `VIR-WEB-003` — Rental payment flow
- `VIR-WEB-004` — Source Sale payment flow
- `VIR-WEB-005` — Rental R03 continuation
- `VIR-WEB-006` — MEDIA/MENFESS integration continuation

Semua tetap deferred sampai OWNER membuka kembali scope terkait.

## DONE

- `VIR-WEB-001` — Auth/Security AUTH-003–AUTH-011
- `VIR-WEB-007` — Customer Portal Phase 1: COM-015 Dashboard + COM-016 Order/Payment History
  - `/app` dashboard customer, recent orders/payments, dan empty state selesai.
  - order/payment list-detail customer selesai dengan ownership backend existing dan field customer-safe.
  - CI branch final: backend 1907 passed / 25 skipped; Alembic head/check PASS; frontend lint/build PASS; deployment-config checks PASS.
  - Browser QA dan `git diff --check` tidak dijalankan pada executor ini, jadi tidak diklaim PASS.

Implementation/test/merge evidence tetap tersedia di source, tests, Git history, CI, CHANGELOG, dan canonical project docs.

## Sync & VPS

Task `VIR-WEB-007` tidak memindai/mengubah Notion karena OWNER secara eksplisit meminta task ini dikerjakan tanpa scan/update Notion. Sinkronisasi dashboard dapat dilakukan kemudian bila OWNER meminta.

Agent tidak mengoperasikan VPS tanpa izin. Tidak ada production/provider/live mutation pada task `VIR-WEB-007`.
