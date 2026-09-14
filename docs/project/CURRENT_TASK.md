# VIRALINMAS — Current Task

Status: AKTIF
Terakhir diperbarui: 2026-09-14

## Fokus Saat Ini

**B09D — Broadcast Lifecycle / Ops**.
Status: **NEXT ACTIVE / PLANNED** — dimulai setelah owner menyelesaikan
checkpoint merge B09C yang sedang aktif.

B09C sudah **DONE / VERIFIED** pada commit `bc817dd`. Commit merge dan push tetap
menjadi checkpoint owner. Evidence B09C ada di bawah.

## B09C — Broadcast Delivery Parity — DONE

Branch: `feat/b09c-broadcast-delivery-parity`; commit: `bc817dd`.
Status checkpoint lokal: **DONE / VERIFIED / CODED / AUTOMATED TESTED / LOCAL PASS**.
Targeted re-review: **PASS**.

Cakupan B09C (final):

- batas Telegram kanonik (`4096` pesan, `1024` caption) di
  `backend/app/services/telegram_limits.py`;
- teks di atas batas pesan dipecah deterministik:
  - tag HTML tidak dipotong di tengah;
  - entity (`&amp;`, `&lt;`, `&gt;`, `&quot;`, numeric `&#...;` / `&#x...;`)
    tetap atomik (tidak pernah terbelah di boundary);
  - opening tag dengan atribut (mis. `<a href="...">`) tetap lengkap saat
    dibuka ulang di potongan berikutnya;
  - nesting ditutup/dibuka ulang dengan urutan yang benar;
- fail-closed validation sebelum panggilan Telegram pertama:
  - tag tidak didukung → ditolak;
  - atribut tidak valid → ditolak;
  - entity tidak didukung → ditolak;
  - bare `&` / `<` tidak valid → ditolak;
  - nesting tidak seimbang → ditolak;
  - caption tidak dapat dipecah tanpa melewati bound → ditolak;
- photo/video dengan caption di atas batas dikirim TANPA caption oversized
  DAN tanpa `reply_markup` pada media, lalu teks lengkap menyusul lewat
  jalur teks; button hanya muncul satu kali di bagian teks terakhir
  (fix duplikat reply_markup);
- caption kosong/optional tetap valid; caption teks kosong tetap ditolak;
- kegagalan teks lanjutan direpresentasikan jujur sebagai partial delivery
  (`failed` + `PARTIAL_DELIVERY`, `sent_at` terisi), bukan sukses penuh dan
  bukan retry otomatis;
- retry 429 tetap berlaku untuk bagian pertama; 429 pada bagian lanjutan TIDAK
  memicu resend seluruh snapshot (mencegah duplikat);
- counter/status job tetap koheren setelah kegagalan satu recipient.

Bukti lokal B09C (final):

- targeted delivery parity: **42 passed**;
- broadcast/telegram regression subset: **102 passed**;
- full backend regression: **804 passed, 9 skipped**;
- frontend `npx tsc --noEmit` PASS;
- frontend `eslint .` PASS;
- frontend `next build` PASS (termasuk `/payment/broadcast-jobs` prerender);
- `python -m compileall app scripts` OK;
- `git diff --check` clean;
- Sol targeted final re-review: **PASS**;
- Telegram live, staging, production, dan deployment tetap **BELUM**.

Files changed B09C:

- `backend/app/services/telegram_limits.py` — splitter + validator rewrite;
- `backend/app/services/broadcast_sender_service.py` — fail-closed translation,
  media button fix;
- `backend/tests/test_broadcast_delivery_parity.py` — 16 new regression tests
  (42 total).

B09C frontend (`frontend/app/payment/broadcast-jobs/page.tsx`,
`frontend/lib/broadcast-jobs.ts`) DIPERTAHANKAN dan tetap kompatibel: tidak ada
perubahan API contract broadcast pada batch ini.

## Checkpoint Sebelumnya

### B06 — Support Actions

B06 — Support Actions backend berstatus **BACKEND LOCAL COMPLETE /
AUTOMATED TESTED / POSTGRESQL VERIFIED**. Web mempertahankan domain existing
`payment_support_tickets` dengan lifecycle exact `open`, `replied`, `closed`.
OWNER dapat mengantrikan reply, menutup ticket, dan membuka kembali ticket.
Reply/close tidak mengirim Telegram dari HTTP request: side effect masuk ke
`telegram_actions`, menggunakan target user yang dikunci, idempotency key
deterministik, audit, delivery marker/checkpoint, dan worker fail-closed.

Bukti lokal B06 backend:

- targeted support API/domain/worker/import: **32 passed**;
- broader payment backend regression: **269 passed, 5 opt-in PostgreSQL modules
  skipped**;
- disposable PostgreSQL 17 pada `127.0.0.1:55436/viralinmas_b06_test`:
  Alembic `b04f1a2c3d4e (head)`, `alembic check` clean, same-request replay dan
  reply-vs-close concurrency serta exactly-one worker claim **3 passed**;
- tidak ada migration baru; schema existing dan unique
  `telegram_actions.idempotency_key` tetap dipakai;
- stale worker sebelum delivery dapat direclaim, sedangkan delivery ambigu
  menjadi `failed` dan diblokir dari retry otomatis;
- Telegram live, production, deployment, dan frontend B06 **BELUM**
  diverifikasi/dilakukan.

B04 — Promo Management telah mencapai LOCAL COMPLETE. B03 — Transaction Recovery
Disposable PostgreSQL Harness telah **DONE** untuk scope non-production yang
direncanakan setelah **B03F STAGING HAPPY-PATH E2E PASS**.
B03F-2A berstatus **LOCAL PASS / REAL POSTGRESQL VERIFIED**. Verifikasi awal
menghasilkan **15 passed, 1 skipped**; satu-satunya skip adalah coverage TOCTOU
yang sengaja ditunda ke B03F-2B.

B03F-2B berstatus **CODED / AUTOMATED TESTED / LOCAL PASS** pada commit
`a182140` (`fix(payment): close staging target TOCTOU gap`). Defect dibuktikan
test-first dengan hasil sebelum fix `DID NOT RAISE
PaymentTransactionWorkerSafetyError`: bundle setelah commit terbukti stale.
State PostgreSQL terbaru sekarang di-reload, di-lock, dan divalidasi ulang
sebelum Telegram prepare/use.

B03F-2B.1 menutup liveness gap yang ditemukan saat post-patch review. Kegagalan
staging sebelum delivery sebelumnya mengembalikan transaction ke `pending`,
tetapi membiarkan action `processing`. Action sekarang dilepas ke state kanonis
`planned`, lock fields dibersihkan, dan `attempt_count` dipertahankan. Test
membuktikan action yang sama dapat di-claim kembali dan retry menaikkan
`attempt_count` secara normal.

Final local gates: staging PostgreSQL **16 passed**; staging E2E offline
**29 passed**; related transaction/recovery **93 passed**; total unique gate
tests **138 passed, 0 failed, 0 skipped**; `git diff --check` PASS. Setelah itu,
owner menyelesaikan satu controlled live staging worker run dengan `Processed:
1`, exit code `0`, remaining staging workers `0`, dan mengonfirmasi pesan Telegram
diterima. Production verification tetap **BELUM**.

B03C+D Manual Transaction Recovery + OWNER API sudah **DONE pada level LOCAL PASS
(automated)** dan sudah dipush pada commit `d8f6383`.

### B09B — Broadcast Audience Parity — DONE / MERGED

Commit: `5f26bac`.

Verifikasi terverifikasi:

- pending audience;
- package audience;
- package/package_id invariant;
- idempotency hardening;
- PostgreSQL race handling;
- blocklist retry safety;
- isolated PostgreSQL migration rehearsal;
- Alembic exact supplied-connection proof;
- final Sol + Astra gates PASS.

B09C melanjutkan checkpoint tersebut dan sekarang **DONE / VERIFIED**; rincian
evidence tercatat pada bagian B09C di atas.

Penamaan canonical project:

- GitHub web: `faiqulhikam07/viralinmas-web`;
- local web: `C:\dev-vir\viralinmas-web`;
- future VPS web path: `/root/viralinmas/viralinmas-web`;
- canonical Payment GitHub: `faiqulhikam07/payment-bot`;
- canonical Payment VPS path: `/root/viralinmas/payment-bot`.

B03E Disposable PostgreSQL Recovery Harness **DONE pada level LOCAL PASS**
berdasarkan PostgreSQL nyata lokal yang disposable, setelah B03E-1D menutup
liveness gap stale manual-finalization reclaim.

Bukti verifikasi B03E:

- PostgreSQL disposable: `postgres:16-alpine`;
- target lokal: `127.0.0.1:55432`;
- database khusus test: `viralinmas_b03e_test`;
- Alembic: `8e2f91c6b4a0 (head)`;
- Gate 1 JSONB claim: PASS;
- Gate 2 `FOR UPDATE SKIP LOCKED`: PASS;
- Gate 3 retry-cap manual finalization: PASS;
- Gate 4 Safety: PASS;
- Gate 4 Liveness: PASS setelah corrective microbatch B03E-1D;
- full B03E PostgreSQL suite: **9 passed, 1 warning**;
- related transaction/recovery regression: **93 passed, 3 warnings**;
- `git diff --check`: clean;
- Telegram live/staging/production: **BELUM diverifikasi**.

Implementasi B03E sudah berada pada commit `fcc4b2e`; B03C+D (`d8f6383`) dan
B03E tercakup dalam referensi `origin/main`. Fresh-PC local development setup
sudah **LOCAL PASS** berdasarkan konfirmasi owner 2026-09-11.

## Immediate Next Step

1. Owner menyelesaikan merge/commit/push checkpoint B09C yang sedang aktif.
2. Lanjutkan `B09D — Broadcast Lifecycle / Ops` sebagai batch aktif berikutnya.
3. Pertahankan hasil B09C tanpa memperluas scope delivery parity.
4. Pertahankan production, VPS, Telegram production, dan production migration
   di luar checkpoint ini.

Roadmap broadcast:

- B09B Broadcast Audience Parity: **DONE** (merged ke `main`, commit `5f26bac`);
- B09C Broadcast Delivery Parity: **DONE / VERIFIED** (commit `bc817dd`);
- B09D Broadcast Lifecycle / Ops: **NEXT ACTIVE / PLANNED**;
- B10 Payment User Control Center: PLANNED;
- B11 regression + Telegram E2E / retry-idempotency: PLANNED;
- B12 PostgreSQL rehearsal/shared roundtrip: PLANNED;
- WEB MILESTONE CLOSEOUT: PLANNED.

## B03F Readiness Audit

- **B03F-2A — LOCAL PASS / REAL POSTGRESQL VERIFIED.** Initial verification:
  **15 passed, 1 skipped**. Skip tunggal adalah deterministic TOCTOU coverage yang
  sengaja dipindahkan ke B03F-2B.
- **B03F-2B — CODED / AUTOMATED TESTED / LOCAL PASS.** Test-first membuktikan
  stale bundle pada boundary validation → commit → prepare/use. Sebelum fix,
  expected safety exception menghasilkan `DID NOT RAISE
  PaymentTransactionWorkerSafetyError`. Fix me-reload dan me-lock action,
  transaction, transaction items, dan package dari PostgreSQL, kemudian
  mengulang snapshot serta staging-target validation sebelum prepare/use.
- **B03F-2B.1 — CODED / AUTOMATED TESTED / LOCAL PASS.** Review menemukan action
  pre-delivery tetap `processing` setelah TOCTOU rejection. Fix mengembalikan
  transaction ke `pending`, action ke `planned`, membersihkan `locked_by`,
  `locked_at`, `processed_at`, dan `next_attempt_at`, serta mempertahankan
  `attempt_count`. Regression mengembalikan target ke allowlist lalu membuktikan
  action yang sama dapat di-claim; claim berikutnya menaikkan attempt secara normal.
- Safety invariant terjaga: tidak ada `delivery_started_at`, tidak ada
  `delivery_checkpoint`, serta zero `send_message` dan zero
  `create_chat_invite_link` pada TOCTOU rejection.
- Final local gates: PostgreSQL **16 passed**; staging E2E offline **29 passed**;
  related transaction/recovery **93 passed**; total **138 passed, 0 failed,
  0 skipped**; `git diff --check` PASS.
- Commit implementation: `a182140` (`fix(payment): close staging target TOCTOU gap`).
- Actual Telegram staging happy-path sudah PASS berdasarkan controlled worker run
  dan konfirmasi pesan owner. Production belum diverifikasi.

### B03F Final staging checkpoint dan batas evidence

- **STAGING HAPPY-PATH E2E PASS:** real local PostgreSQL `viralinmas_staging`,
  dedicated staging bot, controlled allowlists, exact-one candidate, final
  preflight, satu worker run (`Processed: 1`, exit code `0`), serta konfirmasi
  owner bahwa pesan diterima.
- Post-send: transaction `approved`; action `completed`; `attempt_count=1`;
  `processed_at`, `delivery_started_at`, dan `delivery_checkpoint` tersedia;
  lock fields bersih; environment tetap `staging`; target tervalidasi.
- Business finalization: static access, satu entitlement aktif dengan expiry,
  dan satu finalize audit dengan `entitlement_count=1`; `promo_consumed=false`.
- Parent execution gates kembali `false` setelah eksekusi.
- **Production verification tetap BELUM.** Evidence ini tidak membuktikan
  universal exactly-once Telegram delivery. Optional no-resend rerun dipindahkan
  ke B11.

## B04 Promo Management

Status: **LOCAL COMPLETE / AUTOMATED TESTED / LOCAL BUILD PASS / LOCAL BROWSER SMOKE PASS**.

Evidence yang sudah valid untuk lokal/non-production:

- Backend API foundation sudah committed/pushed pada commit
  `1740bae` (`feat(payment): add promo management API foundation`).
- Promo lifecycle implemented menggunakan `is_active BOOLEAN NOT NULL DEFAULT TRUE`.
- Promo lama tetap aktif setelah migration;
- Promo inactive menolak reservation baru;
- Reserved row yang sudah ada masih dapat dikonsumsi/dilepas;
- Quota semantics tetap berlaku sesuai quota semantics;
- OWNER lifecycle endpoint sudah diimplementasikan;
- `AuditLog` activate/deactivate sudah diimplementasikan;
- Reservation idempotency sudah diimplementasikan;
- Quota consistency sudah diimplementasikan;
- Legacy promo release defect tanpa `transaction_code` sudah direproduksi test-first
  dan diperbaiki secara fail-safe: bila tidak ada durable `transaction_code`,
  sistem tidak melakukan speculative raw promo decrement; tidak ada schema change
  yang diperlukan untuk fix ini.
- Targeted Web test suite: **18 passed, 1 skipped, 1 warning**.
- B04-H migration `b04f1a2c3d4e_add_promo_lifecycle.py` berhasil dieksekusi pada
  disposable local real PostgreSQL.
- Alembic current head: `b04f1a2c3d4e`.
- Real PostgreSQL concurrency race: **1 passed, 0 skipped**.
- Payment reference targeted regression setelah legacy promo fix: **14 passed**.
- Frontend Promo Management sudah CODED untuk list/create/edit/lifecycle dengan
  OWNER guard, fixed/percent validation, inactive state, dan request-state guard.
- CORS preflight PUT/PATCH: PASS.
- Closeout regression memperbaiki `kuota=null` agar benar-benar berarti tidak
  terbatas; focused promo backend terbaru: **21 passed, 3 warnings**.
- TypeScript, ESLint, Next.js build, dan `/payment/promos` prerender: PASS.
- Final local browser smoke PASS:
  - `GET /payment/promos` → `200`
  - `PUT /payment/promos/{kode}` → `200`
  - `PATCH /payment/promos/{kode}/lifecycle` → `200`
  - `fixed -> percent` berhasil
  - `percent -> fixed` berhasil
  - unlimited quota berhasil
  - deactivate/activate berhasil
  - refresh persistence berhasil
  - invalid `ABC/DEF` ditolak di client-side dan tidak mengirim POST
- Klasifikasi bukti: **LOCAL REAL POSTGRESQL PASS**.

Yang masih belum termasuk / tetap di luar scope:

- destructive delete;
- integrasi transaksi Web end-to-end karena jalur transaksi customer canonical
  masih berada di Payment Bot;
- production verification, production deployment, VPS, live Telegram, live migration,
  dan deploy.

Kesimpulan status:

- **B04 Promo Management dinyatakan LOCAL COMPLETE / AUTOMATED TESTED /
  LOCAL BUILD PASS / LOCAL BROWSER SMOKE PASS.**
- **Production belum diverifikasi, belum dideploy, dan out of scope untuk checkpoint ini.**

## CI Baseline

Repository memiliki private GitHub automatic audit baseline di
`.github/workflows/ci.yml`.

Covered by existing workflow:

- Backend job: `ubuntu-latest`, Python `3.12`, PostgreSQL service, `APP_ENV=test`, `TELEGRAM_LIVE_EXECUTION=false`
- Backend: install via `backend/requirements.txt`, Alembic `upgrade head`/`current`/`check`, `python -m pytest -q`
- Frontend: Node `22`, `npm ci`, `npm run lint`, `npm run build`
- Deployment config validation: shell scripts, Nginx configs, production environment contract

No duplicate CI workflow was created. Existing workflow already satisfies the private-repo automatic audit baseline without introducing production or Telegram side effects.

## Baseline Dokumentasi

### Batch 00-DOCS — Documentation Cleanup & PRD Baseline

Status: DONE

Tujuan:

- menetapkan Master PRD sebagai sumber utama arah produk;
- menetapkan Master Checklist sebagai sumber utama status implementasi;
- merapikan struktur dokumentasi;
- memindahkan dokumentasi lama ke archive;
- menghilangkan referensi aktif yang redundant/stale;
- memastikan README dan AGENTS memakai source of truth terbaru;
- memastikan repository development aktif mengarah ke
  `faiqulhikam07/viralinmas-web`.

Batch 00 telah melalui final review dokumentasi dan konsistensi source of truth
telah dirapikan.

## Source of Truth

Urutan acuan project:

1. keputusan terbaru owner;
2. `docs/prd/VIRALINMAS_MASTER_PRD.md`;
3. `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`;
4. `docs/project/CURRENT_TASK.md`;
5. `docs/project/DECISIONS.md`;
6. `docs/project/MIGRATION_PARITY.md`;
7. dokumentasi teknis terkait;
8. source code + automated test sebagai fakta implementasi aktual;
9. `docs/archive/` hanya sebagai referensi historis.

## Repository Development

Repository aktif:

`faiqulhikam07/viralinmas-web`

Workspace lokal aktif:

`C:\dev-vir\viralinmas-web`

Future VPS web path:

`/root/viralinmas/viralinmas-web`

Development dilakukan lokal melalui VS Code. GitHub digunakan sebagai remote
development, source history, backup history, dan continuity layer antar sesi.

Canonical Payment adalah `faiqulhikam07/payment-bot` dengan VPS path
`/root/viralinmas/payment-bot`, dan tetap menjadi baseline FINAL business logic
Payment Bot. Snapshot legacy hanya digunakan dari `_archive/` untuk
audit/read-only bila diperlukan.

## Status Batch Sebelumnya

### Batch 01 — Transaction Decision Queue

Status: LOCAL PASS

Owner sudah melakukan local verification dan menyatakan batch lolos.

### Batch 02 — Transaction Decision Worker / Finalizer

Status: LOCAL PASS

Status verifikasi aktual:

- CODED;
- targeted automated test: 18 passed;
- related regression test: 54 passed;
- `git diff --check`: clean;
- LOCAL-SMOKE: PASS — production worker menolak tanpa explicit flag dan tetap
  menolak SQLite/development runtime;
- E2E-STAGING: belum dilakukan;
- PRODUCTION: belum diverifikasi.

### B03A — Ambiguous Retry Guard

Status: DONE + PUSHED

Commit: `3d5cefa`.

### B03B — Transaction Recovery Readiness

Status: DONE + PUSHED

Commit: `11c8e86`.

### B03C+D — Manual Transaction Recovery + OWNER API

Status: DONE pada level LOCAL PASS (automated) + PUSHED

Commit: `d8f6383`.

Endpoint OWNER:
`POST /api/v1/telegram-actions/{action_id}/transaction-recovery`.

Recovery `DELIVERED` membentuk durable manual delivery checkpoint dan
finalization permission tanpa Telegram resend. Recovery `NOT_DELIVERED` hanya
boleh kembali ke retry-safe path sebelum retry cap.

Telegram staging happy-path kini sudah PASS. Production tetap belum diklaim.

## Checkpoint B03E

Implementasi: commit `fcc4b2e`. Status: **DONE / CODED / AUTOMATED TESTED / LOCAL PASS**
untuk disposable PostgreSQL recovery harness. Hasil test berikut merupakan
evidence historical audit B03E; PostgreSQL suite tidak diulang pada audit B03F.

### B03E-1A — Disposable PostgreSQL + Alembic + Gate 1

Status: LOCAL PASS

- PostgreSQL 16 disposable dan database test khusus;
- Alembic upgrade sampai head;
- fail-closed PostgreSQL safety guard;
- real PostgreSQL JSONB claim;
- retry-cap negative claim guard.

### B03E-1B — PostgreSQL Row Locking

Status: LOCAL PASS

Real PostgreSQL membuktikan `FOR UPDATE SKIP LOCKED`:

- dua row eligible dapat di-claim worker berbeda tanpa double claim;
- satu row tidak dapat di-claim dua worker bersamaan.

### B03E-1C — Retry Cap + Crash Semantics

Status: LOCAL PASS

- manual finalization pada retry cap tidak menambah attempt;
- Telegram client tidak dipanggil ketika checkpoint delivery sudah ada;
- crash sebelum claim commit dapat rollback dan reclaim;
- crash setelah claim commit terbukti fail-safe;
- stale diagnostic membuktikan generic recovery tidak melakukan Telegram resend.

### B03E-1D — Stale Manual-Finalization Reclaim

Status: LOCAL PASS

Real PostgreSQL awalnya mereproduksi liveness gap:

`processing + retry cap + manual recovery delivery checkpoint + stale lock`
tidak dapat di-claim kembali.

Corrective microbatch mengizinkan reclaim **finalization-only** untuk state
tersebut tanpa:

- mengurangi `attempt_count`;
- menghidupkan kembali `manual_finalization_pending`;
- membuka generic retry;
- memberikan Telegram delivery attempt baru.

Setelah fix:

- Gate 4 Safety: PASS;
- Gate 4 Liveness: PASS;
- full PostgreSQL suite: 9 passed;
- related regression: 93 passed.

## Owner Workflow — Chat / Work / VS Code

Ringkasan workflow ada di [`docs/tools-owner/VIRALINMAS_AI_OPERATING_RULES.md`](../tools-owner/VIRALINMAS_AI_OPERATING_RULES.md).

Ringkas:

- **GPT Chat** = Technical Lead / Orchestrator / Reviewer.
  Chat menentukan scope, menganalisis source/output, memberi command
  PowerShell siap copas, dan memutuskan checkpoint berdasarkan evidence.
- **GPT Work** = Local Executor.
  Work membaca repo lokal, mengedit file dalam batch yang sudah jelas,
  menjalankan test/diff-check, lalu mengembalikan evidence. Work berhenti
  sebelum commit/push kecuali owner memberi instruksi eksplisit.
- **VS Code / Owner** = terminal, manual review, staging, commit, push.
- **GitHub** = source history + remote checkpoint + continuity.

Jika Work tersedia, gunakan untuk eksekusi lokal yang sudah memiliki scope dan
acceptance criteria. Jika Work sedang limit/tidak tersedia, lanjutkan dengan
GPT Chat + VS Code tanpa mengubah workflow safety.

## Fresh PC / Warnet Validation

Dokumen bootstrap:
`docs/tools-owner/START_HERE.md`.

Status: **LOCAL PASS**, dikonfirmasi owner 2026-09-11:

- PostgreSQL lokal berjalan dan database `viralinmas_dev` tersedia;
- Alembic upgrade head berhasil;
- DEV owner berhasil di-seed;
- backend dan frontend dapat dijalankan;
- DEV login berhasil;
- repository lokal dapat diakses.

Validasi ini hanya membuktikan setup development lokal. Telegram staging
happy-path kemudian dibuktikan pada checkpoint B03F; production verification
tetap **BELUM**.

## Larangan

- jangan deploy/push production tanpa approval owner;
- jangan menyentuh production database;
- jangan menampilkan atau mengubah credential/token production;
- jangan menjalankan Telegram live side effect untuk pengujian tanpa environment khusus;
- jangan menggunakan `git add .`;
- jangan menyatakan DONE/STAGING/PRODUCTION tanpa evidence;
- jangan memperluas scope ke Public Web, Rental, Media Bot, Monitor Bot, atau
  Menfess sebelum dependency roadmap terpenuhi.
