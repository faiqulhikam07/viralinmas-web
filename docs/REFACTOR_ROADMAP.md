# WEB — REFACTOR ROADMAP

**Status:** OWNER OPENED — AUDIT/PLANNING ACTIVE, implementation tetap perlu task resmi.

OWNER pada 2026-10-13 memilih memulai WEB lebih dulu. Refactor dimulai dari audit/architecture freeze terhadap latest main; roadmap ini tetap bukan Task ID dan tidak memberi izin production/deploy.

## Urutan refactor WEB

1. Audit ulang latest main WEB dan petakan contract existing yang sudah verified.
2. Pisahkan KEEP / PORT / REMOVE / PARKIR, terutama legacy PAYMENT/demo/seed dan shared DB assumptions.
3. Bekukan target architecture WEB tanpa menyentuh sibling repo: React/TypeScript frontend, Go core backend candidate, Python hanya specialized integration bila benar-benar diperlukan, PostgreSQL candidate.
4. Bentuk implementation task resmi per batch kecil/vertical slice; jangan giant rewrite.
5. Integrasi PAYMENT/MEDIA/MENFESS ditambahkan berdasarkan contract bot yang benar-benar sudah tersedia saat batch tersebut dikerjakan; jangan menebak contract yang belum final.

## Target arsitektur kandidat

### Frontend
- TypeScript + React.
- Framework final dipilih saat refactor gate: Next.js stable bila SSR/SEO/public storefront bernilai; React + Vite bila aplikasi dominan client/dashboard dan simplicity lebih penting.
- Business/security authority tidak berada di frontend.

### Core backend
- Go sebagai kandidat utama untuk WEB core:
  - auth/session/RBAC;
  - customers/users;
  - catalog;
  - orders;
  - payments;
  - settings;
  - audit;
  - API;
  - database transaction/business rules.

### Python integration
Python hanya untuk specialized integration yang memang mendapat manfaat dari ecosystem bot/media/automation. Jangan membuat backend kedua yang menduplikasi business domain Go.

### Database
PostgreSQL adalah kandidat utama source-of-truth WEB. Final schema/ownership ditetapkan setelah contract bot dibekukan.

Redis/cache/queue tidak wajib; hanya ditambah jika ada kebutuhan terukur.

## Cleanup besar

- Audit legacy PAYMENT models/services/migrations/seed/demo yang kebawa ke WEB.
- Pertahankan hanya contract/schema yang masih canonical.
- Fresh database target: schema valid, data awal kosong.
- Test/demo data harus explicit test fixture/disposable, bukan dependency runtime.
- Pecah frontend/backend monster files.
- Rapikan workspace, dependency, build/test, worker/scheduler, upload/file storage.
- Jangan menghapus migration/compatibility hanya karena terlihat lama; audit consumer/history dahulu.

## Account & bot integration

Target account WEB dapat memakai Telegram identity sebagai basis account/session sesuai security contract.

WEB tidak boleh menjadi shared-database writer ke bot. Integrasi dilakukan melalui API/event/read-only contract yang disepakati per domain.

## MEDIA di WEB

MEDIA tetap authority katalog/video. WEB memberi streaming kepada member berdasarkan Telegram identity + entitlement package.

WEB tidak membuat library video kedua dan tidak menyimpan binary video di PostgreSQL.

Object storage/provider dipilih setelah PoC; permanent public URL tidak menjadi access control.

## Batasan

- OWNER sudah membuka WEB untuk audit/refactor planning pada 2026-10-13.
- Tidak ada deploy/production migration dari roadmap ini.
- Jangan implementasi Go rewrite/React restructure hanya karena file ini ada.
