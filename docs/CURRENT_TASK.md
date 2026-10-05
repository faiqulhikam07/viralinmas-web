# WEB — TASK LEDGER

**Repo state:** ACTIVE — VIR-WEB-008 BELUM  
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

### VIR-WEB-008 — Navigation IA + State-Preserving Back + terminology berbasis research

**Tujuan**

Rapikan information architecture dan navigation WEB agar menu, label, grouping, breadcrumb/Back, serta state halaman sesuai domain produk dan lebih mudah dipahami berdasarkan source aktual + research UX/web terbaru.

**Scope**

1. Audit navigation USER/owner/admin surfaces yang ada di WEB; top-level berdasarkan domain/tujuan, bukan kumpulan action acak atau layer kosong.
2. Perkuat information scent label/judul; kurangi intermediate page/hub yang hanya menambah interaction cost tanpa nilai.
3. Untuk WEB, terapkan prinsip shared secara native web: route/navigation state, browser Back, breadcrumb, list/detail, tab/filter/search/pagination preservation. Jangan meniru Telegram Same-Surface secara literal.
4. Back harus kembali satu logical step dan sebisa mungkin restore page/filter/search/tab/entity origin yang sah.
5. Audit terminology dan microcopy navigation dengan source aktual + research current/authoritative; rename hanya bila lebih tepat terhadap fungsi nyata.
6. Sebelum coding, lakukan research terarah pada standard/accessibility/web navigation current (mis. platform design guidance, W3C/WCAG, UX research). Research tidak boleh memperluas scope atau membuat task baru.
7. Pertahankan auth/re-auth, authorization, idempotency, payment/shared contract, customer ownership, data/security semantics, dan responsive/accessibility contracts existing.

**Acceptance**

- Navigation hierarchy/labels menjelaskan destination dengan jelas dan tidak memiliki hop redundan yang jelas tidak bernilai.
- Browser/app Back + breadcrumb/list-detail mengembalikan logical context dan preserve state relevan bila arsitektur memungkinkan.
- Terminology konsisten dengan fungsi aktual dan role/audience.
- Tidak ada auth/business/data/security semantic drift.
- Focused frontend/backend tests + lint/build + proportional regression sesuai area yang berubah PASS sebelum merge/push main.
- Research/source anchors yang memengaruhi implementation dicatat singkat.

**Guardrail**

WEB only. Jangan menyentuh bot repos atau production. Runtime default STAGING dan resource staging hanya yang OWNER sediakan/tercatat.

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

Agent tidak mengoperasikan VPS. GPT Chat menyiapkan command block sesuai VPS rules/state; OWNER menjalankan dan mengirim output kembali. Tidak ada production/provider/live mutation tanpa izin OWNER eksplisit.
