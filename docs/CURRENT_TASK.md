# WEB — TASK LEDGER

**Repo state:** NO ACTIVE TASK  
**Updated:** 2026-10-06

Repo: `faiqulhikam07/viralinmas-web`

## Rule

- `BELUM` = task resmi yang boleh dikerjakan.
- `PARKIR` = jangan dikerjakan.
- `DONE` = implementation + required automated test + merge/push `main` selesai.
- Manual OWNER/staging test tidak menahan task di BELUM. Same-scope finding membuka Task ID yang sama; requirement baru memakai task baru.
- Task ID WEB memakai `VIR-WEB-###` dan harus sama di Notion + GitHub.
- “Selesaikan yang belum” = kerjakan semua BELUM WEB satu per satu.

## BELUM

**NO ACTIVE TASK.**

## PARKIR

- `VIR-WEB-002` — Payment Gateway Web
- `VIR-WEB-003` — Rental payment flow
- `VIR-WEB-004` — Source Sale payment flow
- `VIR-WEB-005` — Rental R03 continuation
- `VIR-WEB-006` — MEDIA/MENFESS integration continuation

Semua tetap deferred sampai OWNER mengubah status menjadi BELUM.

## DONE

- `VIR-WEB-001` — Auth/Security AUTH-003–AUTH-011

Implementation/test/merge evidence tetap tersedia di source, tests, Git history, CHANGELOG, dan canonical project docs.

## Sync & VPS

Setiap task wajib disinkronkan Notion ↔ GitHub di awal dan akhir. GPT Chat adalah bridge; Kilo hanya local + GitHub.

Agent tidak mengoperasikan VPS. GPT Chat menyiapkan command block sesuai VPS rules/state; OWNER menjalankan dan mengirim output kembali. Tidak ada production/provider/live mutation tanpa izin OWNER eksplisit.
