# VIRALINMAS — CROSS-REPO REFACTOR ROADMAP

**Status:** STRATEGIC PLAN ONLY.

Dokumen ini menyimpan keputusan refactor lintas repo. Repo-specific detail berada di masing-masing `docs/REFACTOR_ROADMAP.md`.

Keberadaan roadmap tidak membuat task executable. OWNER menentukan kapan setiap repo mulai refactor.

## Sequence keputusan OWNER saat ini

1. Deploy/stabilkan scope yang sudah siap.
2. Selesaikan PAYMENT, MEDIA, MENFESS sebagai bot utama yang akan terintegrasi ke WEB.
3. Bekukan contract antardomain.
4. OWNER membuka WEB lebih dulu pada 2026-10-13; mulai dari audit/architecture freeze, bukan giant rewrite.
5. Refactor dilakukan repo-per-repo; jangan giant cross-repo commit.
6. Deploy phase dan refactor phase tidak dicampur.

## Baseline bahasa

### Telegram bots / automation
Python tetap bahasa utama.

Semua bot diarahkan ke **satu Python minor baseline yang sama**. Bukan wajib versi paling baru; pilih versi stabil terbaik pada saat refactor setelah dependency/CI/runtime compatibility test. Kandidat arah saat ini: Python 3.14.x.

### WEB
Kandidat arsitektur:
- Frontend: TypeScript + React.
- Core backend: Go.
- Python: specialized Telegram/media/automation integration bila dibutuhkan, bukan duplikat core backend.

## Data architecture

Arah portfolio:
- database source-of-truth per domain, tidak ada shared writer baru;
- PostgreSQL kandidat utama untuk domain relational;
- cross-domain integration melalui API/event/read-only contract;
- Redis/cache/queue hanya jika kebutuhan terukur;
- file/video besar disimpan di object/file storage, bukan blob besar di PostgreSQL.

## MEDIA & streaming

Target:
- Telegram tetap channel source/delivery dan mendukung download/cache sesuai platform;
- WEB memberi streaming sesuai Telegram identity + entitlement/package;
- MEDIA menjadi authority katalog/video;
- object storage menjadi storage binary;
- database menyimpan metadata, access mapping, checksum, object key, Telegram refs;
- storage provider free-first boleh diuji, tetapi provider final wajib lolos PoC reliability/API/Terms/rate-limit/recovery;
- backup menggunakan independent copies + checksum/manifest + incremental replication.

## Refactor quality rules

### Classification
- KEEP — aktif dan sesuai produk.
- REFACTOR — aktif tetapi struktur/quality buruk.
- REMOVE — terbukti dead/duplicate/obsolete.
- PARKIR — keputusan produk belum jelas; jangan campur ke active runtime.

### File-size guideline
- 0–300 lines: normal
- 300–500: masih wajar
- 500–800: review split
- >800: harus punya alasan kuat
- >1000: default pecah

Ini guideline, bukan lint rule mutlak.

### Workflow
AUDIT → dependency/runtime map → classify → clean → modularize → normalize → focused tests → full/proportional regression → migration/storage checks → docs sync → merge.

Jangan memindah ratusan file lalu baru test di akhir. Gunakan checkpoint/domain-sized changes.

## Repo focus

- PAYMENT: domain modularization, monster-file split, DB ownership, WEB contract.
- MEDIA: modularization, canonical metadata/storage architecture, streaming, video durability/recovery.
- MENFESS: handler/service split, privacy-first persistence, WEB contract.
- AUTOPOST: lighter cleanup, Python/tooling alignment, runtime/handler modularity.
- OPS: OPS-020 sudah major-refactor; lanjut hanya evidence-driven cleanup/runtime packaging.
- WEB: OWNER OPENED 2026-10-13; audit/rewrite core lebih dulu, legacy PAYMENT cleanup, Go backend + React frontend candidate, fresh clean DB. Sibling bot contract hanya dikonsumsi bila sudah canonical.

## Safety

- Roadmap bukan task ledger.
- Production/runtime mutation selalu terpisah.
- Jangan mengubah bahasa/database/storage hanya demi keseragaman tanpa test/migration/rollback plan.
- Source authority tetap repo masing-masing.
