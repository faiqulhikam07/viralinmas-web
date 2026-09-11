# B03F — Telegram Staging Readiness Audit

Tanggal: 2026-09-11. Baseline: `main`, HEAD `64ae265`.
Status terbaru: **B03F DONE — STAGING HAPPY-PATH E2E PASS**. Bagian readiness di
bawah mempertahankan evidence historis B03F-1; checkpoint final terdapat pada
bagian terakhir dokumen.

## Tujuan dan batas evidence

Menilai kesiapan transaction/recovery Telegram E2E non-production dan menyiapkan
scope implementasi. Audit membaca source dan menjalankan test non-live; tidak
mengubah source, test, migration, environment, deployment, atau Docker config.
Lima perubahan docs-sync existing dipertahankan dan dirapikan sesuai scope owner.

B03A `3d5cefa`, B03B `11c8e86`, B03C+D `d8f6383` sudah DONE pada level existing.
B03E `fcc4b2e` **DONE / CODED / AUTOMATED TESTED / LOCAL PASS** untuk exact scope
disposable PostgreSQL recovery harness: JSONB, SKIP LOCKED, retry cap, recovery
safety/liveness; 9 PG tests + 93 regression adalah evidence historical yang valid.
Audit B03E sendiri membatasi scope ke PostgreSQL dan mencatat Telegram sebagai
belum diverifikasi. Karena itu Telegram E2E dilanjutkan di B03F, bukan dianggap
lulus bersama B03E. B03 keseluruhan tetap IN PROGRESS.

Fresh-PC setup LOCAL PASS berdasarkan konfirmasi owner, termasuk DEV login.
Itu tidak membuktikan staging Telegram atau provisioning resource staging.

## Current architecture dan source yang diperiksa

Path berikut relatif terhadap root repository.

| Komponen | Source / fungsi aktual | Temuan |
|---|---|---|
| Enqueue OWNER | `backend/app/api/v1/payment_transaction_decisions.py`; `backend/app/services/payment_transaction_decision_service.py:queue_transaction_decision` | API approve/reject, explicit confirmation, transaksi pending; audited outbox, stable idempotency key per transaction/decision |
| Worker CLI | `backend/scripts/telegram_transaction_worker_production.py:main` | Entrypoint aktual `python -m scripts.telegram_transaction_worker_production`; bounded `--max-jobs`, explicit `--execute-production`, claim commit sebelum execute |
| Worker/finalizer | `backend/app/services/payment_transaction_worker_service.py` | `validate_transaction_action`, `claim_next_production_transaction_action`, `execute_approval_action`, `execute_rejection_action`, `recover_ambiguous_transaction_action` semuanya contract production |
| Outbox/retry | `backend/app/models/telegram_action.py`; `backend/app/services/telegram_worker_service.py` | Unique idempotency key, row locks, retry cap 3, stale threshold default 120 detik, ambiguous generic retry ditolak |
| Telegram client | `backend/app/services/telegram_api_client.py` | HTTP POST melalui httpx; sendMessage, create/revoke invite, getMe/getChat/getChatMember; client langsung tidak memeriksa execution flags |
| Personal access | `backend/app/services/payment_personal_invite_service.py:provision_personal_invite` | Reuse existing link; create join-request invite dan commit; revoke pada persistence error bersifat best-effort |
| Recovery API | `backend/app/api/v1/telegram_actions.py:recover_transaction_action`; `backend/app/schemas/telegram_action.py` | OWNER + RECOVER; identity strict; recovery dan audit satu commit, tanpa Telegram request |
| Config/health | `backend/app/core/config.py`; `backend/.env.example`; `backend/app/api/v1/telegram_health.py`; `backend/app/services/telegram_health_service.py` | Config mengenal staging, tetapi health memiliki gate terpisah dan bukan bukti execution readiness |
| Helpers lain | `backend/scripts/telegram_membership_worker_staging_e2e.py`, `seed_membership_staging_e2e.py`, `telegram_broadcast_staging_smoke.py` | Ada contoh allowlist staging membership/broadcast; bukan harness transaksi. Tidak dijalankan |
| Deployment | `deploy/pm2/ecosystem.config.js`, `deploy/production.env.example`, deployment docs/scripts | PM2 default hanya API/web/payment-bot, tanpa transaction worker; transaction execution template false |
| PostgreSQL harness | `docker-compose.b03e.yml`; `backend/tests/test_payment_transaction_recovery_postgres.py` | PostgreSQL 16 disposable, DB/port/user khusus; opt-in APP_ENV=test dan semua flags false. Bukan staging Telegram |

Alur approve: OWNER API → action planned → claim processing → transaction
processing → static/personal access → durable delivery_started_at → sendMessage
→ durable delivery_checkpoint → approved + promo + entitlement + audit + action
completed dalam finalization transaction.

Alur reject: keputusan rejected + promo release + audit di-commit **sebelum**
notifikasi Telegram; checkpoint keputusan mencegah promo release diulang.

## Execution gates aktual

| Lapisan | Syarat |
|---|---|
| Enqueue executable | `APP_ENV=production`, `TELEGRAM_LIVE_EXECUTION=true`, `TELEGRAM_TRANSACTION_EXECUTION_ENABLED=true`; payload menyimpan environment, contract_version=2, worker_ready=true |
| CLI | `--execute-production`, max-jobs > 0, delay >= 0 |
| Runtime sebelum getMe | Dialect PostgreSQL; APP_ENV production; nama DB exact sama dengan `PAYMENT_IMPORT_PRODUCTION_DATABASE` nonempty; dua Telegram flags true; token tersedia; `TELEGRAM_PAYMENT_EXPECTED_BOT_ID` positif |
| Bot identity | getMe ID harus sama dengan expected bot ID sebelum claim |
| Claim/action | Payment approve/reject saja; production payload, execution_enabled=true, worker_ready=true, contract v2; SKIP LOCKED; retry cap atau exception finalization-only tervalidasi |

Nama DB production diverifikasi; guard tersebut **tidak** mengikat host/port/role
dan tidak menyediakan allowlist target transaksi untuk staging. Flag
`PAYMENT_IMPORT_ALLOW_PRODUCTION` bukan gate transaction worker.

Development enqueue tetap execution_enabled=false. Runtime CLI menolak development,
test, dan staging. Namun `TELEGRAM_LIVE_EXECUTION=false` bukan pemutus universal:
raw client dan fungsi execute menerima client langsung. `TELEGRAM_HEALTHCHECK_ENABLED`
default Settings adalah true, tidak tercantum dalam backend template; endpoint
health OWNER dapat memanggil getMe/getChat walau mutation flags false jika token
tersedia. Untuk audit non-live health harus false; tidak memanggil endpoint ini.

`APP_ENV=staging` saja belum cukup: staging membutuhkan global live flag, staging
execution flag, exact runtime database identity, bot identity, dan target allowlist.
Jangan memakai APP_ENV=production atau mengganti payload menjadi production sebagai
jalan pintas staging.

## Safety invariants dan batas no-duplicate

- Pertahankan exact transaction_items/package snapshot, transaction/user/code
  matching, OWNER confirmation, unique outbox key, row locking, serta atomic audit.
- Marker delivery di-commit sebelum send. Jika marker ada tanpa checkpoint,
  auto-resend diblokir; tidak boleh menyimpulkan NOT_DELIVERED dari timeout saja.
- DELIVERED memerlukan bukti owner + message_id/chat_id penerima. Endpoint hanya
  memvalidasi identity/state, tidak memeriksa bukti pesan di Telegram. Finalize
  tanpa resend; pada retry cap tidak menambah attempt. NOT_DELIVERED hanya di
  bawah cap, tanpa reset budget; reject tetap rejected.
- Reclaim B03E khusus stale processing pada retry cap dengan manual checkpoint
  valid: finalization-only. Jangan diganti generic stale recovery terlebih dulu,
  karena helper generik dapat mengubahnya menjadi failed dan menghilangkan
  eligibility reclaim. Worker CLI sendiri tidak menjalankan generic stale sweep.
- Worker transaksi memperlakukan exception pada **send/checkpoint sesudah marker**,
  termasuk 429, sebagai ambiguous. Retry-after client bukan bukti bahwa transaction worker
  telah memiliki automatic 429 retry yang aman; jangan mengubah policy dalam staging.
- `result.telegram_api_called=true` dari finalizer adalah metadata legacy, bukan
  bukti request baru saat recovery. Hitung request aktual dan periksa checkpoint.

Exactly-once delivery universal **belum dibuktikan**. Source tidak mengirim
idempotency key Telegram pada sendMessage; ada gap antara penerimaan Telegram
dan commit checkpoint. Bukti E2E yang ditargetkan: satu pesan untuk kasus sukses,
nol resend pada DELIVERED/ambiguous, dan satu finalisasi bisnis. Catat action ID,
transaction code, request count, message/chat ID, audit count, promo/reservation,
entitlement/expiry sebelum-sesudah; jalankan ulang worker dan bandingkan snapshot.
Untuk pesan ambigu, bukti observasi owner diperlukan; ketidakpastian berarti STOP.

## Staging isolation requirements

1. PostgreSQL staging terpisah dari production, `viralinmas_dev`, dan B03E test DB;
   rekomendasi nama khusus `viralinmas_b03f_staging` (proposed). Exact host/port/DB/role
   harus dikunci. Role hanya berhak pada database ini; Alembic head, data sintetis,
   run ID/fixture manifest, tanpa dump production. SQLite tidak membuktikan JSONB/locks.
2. Bot khusus staging dengan expected ID positif; secret hanya di environment
   restricted staging. Owner memastikan bot bukan bot production dan tidak menjadi
   admin grup/channel production. Ketersediaan bot/token tidak diperiksa pada audit ini.
3. User test yang menyetujui pengujian dan sudah memulai chat bot; grup/channel test
   khusus, bot memiliki hak invite sesuai kebutuhan. ID numerik exact, bukan judul
   grup atau username saja. Availability dan permission: UNKNOWN sampai preflight owner.
4. Allowlist recipient dan **semua** package.group_id, existing personal invite,
   serta static link yang akan masuk pesan. Static link dapat memberikan akses
   production meski recipient bot sudah test; DB sintetis saja tidak cukup tanpa
   validasi link. Guard harus berlaku pada request boundary dan snapshot sebelum send.
5. API/worker staging proses terpisah, explicit opt-in CLI dan transaction flags;
   membership, broadcast, healthcheck tetap false kecuali pemeriksaan read-only
   terkontrol. Tidak ada bot owner-panel/worker lain yang memproses fixture yang sama.
   Worker default dry-run, satu action/run teridentifikasi, tanpa auto-start PM2.
6. Selesaikan seluruh pemeriksaan lokal sebelum getMe; mismatch bot dari getMe
   menghentikan semua request berikutnya. Semua mutasi membutuhkan approval eksekusi
   owner tersendiri. Simpan evidence tanpa token, credential, atau link akses lengkap.

## Test matrix untuk implementation/E2E berikutnya

Semua baris Telegram nyata berikut **BELUM dijalankan**. Fault injection terlebih
dahulu memakai fake transport pada PostgreSQL terisolasi, bukan sengaja menyebabkan
network failure tak terkontrol terhadap Telegram nyata.

| Kasus | Evidence/acceptance yang wajib |
|---|---|
| Gate negatif | Wrong env/DB endpoint/role, missing opt-in, flags false, wrong recipient/package/link ditolak sebelum network; wrong getMe identity tidak lanjut mutasi; queue tetap aman |
| Approve static | Satu send ke user test, checkpoint valid, approved, promo/entitlement/audit tepat sekali; rerun worker tidak send/finalize ulang |
| Approve personal | Hanya grup test; create/reuse invite terukur, simpan/reuse link, tanpa akses/link production; crash provisioning menjadi kasus tersendiri |
| Reject | Alasan benar, rejected dan promo release sekali sebelum send; retry/finalize tidak mengulang keputusan |
| DELIVERED approve/reject | Fault sesudah send sebelum checkpoint, action ambiguous failed; owner RECOVER dengan identity valid; nol request send/invite saat finalisasi, termasuk retry cap |
| NOT_DELIVERED approve/reject | Inject kegagalan sebelum transport mengirim tetapi setelah marker; generic retry ditolak, owner recovery di bawah cap, attempt tidak reset; satu send berikutnya; reject decision tetap final |
| Retry cap | Cap 3 memblokir generic retry/NOT_DELIVERED; DELIVERED memberikan finalization-only; payload/checkpoint invalid fail-closed |
| Crash/restart | Sebelum claim commit: rollback/reclaim; setelah commit sebelum marker: state/liveness dibuktikan; sesudah send tanpa checkpoint: no-resend + manual recovery; sesudah checkpoint sebelum finalizer: nol resend; stale manual finalization di cap: reclaim tanpa attempt baru |
| Concurrency/idempotency | Dua worker pada PostgreSQL, action tidak double claim, rerun recovery/queue ditolak sesuai state, bisnis tidak double-finalize; uji lock melewati stale threshold terpisah dari proses crash |
| API recovery | OWNER/ADMIN/unauthenticated, RECOVER exact, wrong identity, atomic rollback recovery+audit pada PostgreSQL; DEV login PASS bukan pengganti kasus ini |

## Blockers dan keputusan yang perlu review

- **Implementasi:** belum ada contract/CLI transaction staging dan guard isolasi
  menyeluruh. Helper membership/broadcast tidak boleh langsung dipakai untuk transaksi.
- **Resource:** endpoint/role DB staging, bot ID, user/chat/link allowlists, permission
  bot dan bukti user consent belum diverifikasi. Audit ini tidak meminta secret.
- **Crash sebelum send:** `_claim_transaction_processing` hanya menerima pending
  atau processing dengan checkpoint. Crash setelah transaction processing commit
  tetapi sebelum marker dapat meninggalkan state yang tidak dapat dilanjutkan
  melalui claim normal/manual ambiguous recovery. Ini gap yang diinferensikan dari
  source, belum direproduksi pada sesi ini; perlu test/runbook sebelum kasus live.
- **Personal invite:** createChatInviteLink terjadi sebelum commit record; hard
  crash/timeout dapat meninggalkan orphan invite, sedangkan revoke hanya best-effort.
  Tidak boleh menyebut provisioning exactly-once. Reproduksi non-live dan review
  kebijakan recovery diperlukan sebelum dynamic-invite E2E fault execution.
- **Operasional:** generic stale recovery bukan runbook transaction lengkap;
  coexistence owner-panel bot dan web worker belum diaudit lintas repo pada batch ini.
  Jalankan hanya satu executor untuk fixture staging; cutover production tetap di luar scope.
- Tidak ada perubahan arsitektur/safety fix dilakukan dalam audit. Temuan di atas
  dikembalikan ke GPT Chat/owner; jangan menutupnya dengan reset state/payload manual.

## Implementation scope B03F-1 (diterapkan pada working tree)

Table berikut adalah implementation scope B03F-1 yang sekarang sudah diterapkan
pada working tree. Status ini tidak menyatakan perubahan sudah committed atau
pushed.

| File | Perubahan yang diusulkan |
|---|---|
| `backend/app/core/config.py` | Settings staging transaction terpisah: opt-in default false, exact DB endpoint/role, expected test bot ID dan allowlists user/chat/package/link; tidak mengubah default production |
| `backend/app/services/payment_transaction_decision_service.py` | Enqueue staging hanya untuk fixture/target tervalidasi dan gates staging; payload tetap staging. Development tetap non-live; production behavior dipertahankan |
| `backend/app/services/payment_transaction_worker_service.py` | Runtime/claim/action/recovery staging eksplisit; reuse finalizer, guard snapshot + client boundary; production wrapper tetap strict. Tidak menambahkan automatic resend/unsafe stale reset |
| `backend/scripts/telegram_transaction_worker_staging_e2e.py` (baru) | CLI dry-run default, explicit execute-staging opt-in, bounded jobs/run, bot identity preflight, evidence redacted; tidak auto-reset data/action |
| `backend/tests/test_payment_transaction_staging_e2e.py` | Offline/mock staging gate, environment propagation, DB identity verifier, target drift, dry-run, recovery environment, dan invite persistence-failure coverage. Real PostgreSQL JSONB/concurrency/crash verification ditunda ke B03F-2A |

Reuse recovery OWNER API existing; tidak perlu schema migration/frontend/PM2 change.
Jika reproduksi crash memerlukan fix di luar lima file ini, kembalikan sebagai
microbatch corrective terpisah sebelum live case terkait. Acceptance dan runbook
evidence pada dokumen ini diperbarui sesuai implementasi, bukan dianggap sudah ada.

Acceptance criteria sebelum izin actual Telegram E2E:

- Jalur staging tidak memerlukan APP_ENV/payload production; production validator
  tetap menolak action staging dan sebaliknya. Default test/development/dry-run nol network.
- Seluruh isolation negative tests PASS, termasuk static/personal link ke target
  di luar allowlist; database/role tidak bisa mengakses production.
- PostgreSQL membuktikan queue → claim → execute(fake) → checkpoint → finalizer,
  OWNER recovery atomicity, retry cap, crash matrix dan concurrency; existing
  transaction/recovery regression tetap PASS tanpa assertion dilemahkan.
- Crash/liveness dan orphan-invite blockers memiliki evidence + recovery policy
  yang disetujui; unresolved case tidak dijalankan live dan tidak dinyatakan PASS.
- Dedicated resources diverifikasi owner; execution plan berisi run/action/target
  exact, batas job, expected outcomes, stop criteria, dan cleanup staging terbatas.
- Baru setelah approval eksekusi, catat observed Telegram messages + DB evidence
  untuk mengklaim E2E kasus yang benar-benar dijalankan. Production tetap tidak aktif.

## Non-live verification sesi ini

Command dari `backend/`, PowerShell; semua nilai di bawah hanya konfigurasi test:

```powershell
$env:APP_ENV='test'
$env:DATABASE_URL='sqlite+pysqlite:///:memory:'
$env:TELEGRAM_LIVE_EXECUTION='false'
$env:TELEGRAM_TRANSACTION_EXECUTION_ENABLED='false'
$env:TELEGRAM_MEMBERSHIP_EXECUTION_ENABLED='false'
$env:TELEGRAM_BROADCAST_EXECUTION_ENABLED='false'
$env:TELEGRAM_HEALTHCHECK_ENABLED='false'
$env:TELEGRAM_PAYMENT_BOT_TOKEN='non-live-test-placeholder'
$env:TELEGRAM_API_BASE_URL='http://127.0.0.1:1'
$env:B03E_POSTGRES_TEST='0'
.\.venv\Scripts\python.exe -m pytest tests/test_payment_transaction_recovery_api.py tests/test_payment_transaction_worker_batch2.py tests/test_payment_transaction_decision_service.py tests/test_payment_transaction_recovery_regression.py tests/test_telegram_broadcast_client.py -q --tb=short
.\.venv\Scripts\python.exe -m scripts.telegram_transaction_worker_production
```

- Pytest: **97 passed, 3 warnings in 2.02s**, exit 0. Recovery API memakai SQLite
  in-memory dan melarang outbound HTTP; worker/recovery memakai fake DB/client;
  shared client payload tests mengganti `_request` dengan fake. Tidak ada request
  Telegram eksternal. Warning: Starlette/httpx, AnyIO BlockingPortal, Pydantic Field.
- Negative CLI smoke: exit 1, `STOP: --execute-production wajib diberikan.`
  **PASS untuk safety guard**, berhenti sebelum runtime DB/getMe. Ini bukan test
  semua production gates; sisanya diinspeksi dari source dan masuk matrix B03F.
- PostgreSQL B03E suite tidak diulang. Membership/broadcast live smoke dan Telegram
  healthcheck tidak dijalankan. Tidak ada klaim test staging yang belum dilakukan.

## B03F-1 evidence checkpoint

Owner menjalankan evidence offline berikut:

- focused recovery environment tests: **2 passed, 1 warning**;
- final combined offline suite: **126 passed, 3 warnings**;
- `git diff --check`: **PASS**.

Status B03F-1: **CODED / AUTOMATED TESTED / LOCAL PASS — OFFLINE /
NON-LIVE FOUNDATION**.

Status ini tidak berarti STAGING PASS, Telegram E2E PASS, PRODUCTION READY,
PRODUCTION VERIFIED, atau EXACTLY-ONCE VERIFIED.

## Open gaps carried into B03F-2

1. **Database isolation boundary.** Exact staging DB identity guard
   (host/port/database/role) sudah **IMPLEMENTED dan OFFLINE-TESTED** pada worker
   runtime verifier. Belum dibuktikan terhadap disposable PostgreSQL B03F-2A.
   Queue/recovery API mutation boundary belum memiliki equivalent exact DB
   identity guard. Worker akan fail-closed terhadap DB mismatch, tetapi API-side
   DB contamination risk masih perlu diverifikasi dan ditutup sebelum actual
   staging execution.
2. **Target TOCTOU.** Execution-time target drift sebelum validation memiliki
   offline coverage. Race antara validasi current package/link/group, DB commit,
   dan prepare/use access target belum dibuktikan dengan real PostgreSQL
   concurrency. Ini adalah item verifikasi B03F-2A, bukan gap yang dianggap
   resolved.
3. **Recovery after disabling execution.** Staging
   `validate_transaction_action` membutuhkan `TELEGRAM_LIVE_EXECUTION=true` dan
   `TELEGRAM_TRANSACTION_STAGING_EXECUTION_ENABLED=true`; manual recovery staging
   memakai validator tersebut. Perlu keputusan policy apakah owner harus dapat
   melakukan manual recovery tanpa Telegram setelah execution flags dimatikan.
   Ini adalah recovery liveness/policy gap dan belum diperbaiki.

## Explicitly NOT DONE

Telegram staging execution, staging E2E PASS, production verification, production
enablement, dan B04 **BELUM**. Readiness audit selesai bukan izin menjalankan
Telegram. Git add, commit, push, dan deployment tidak dilakukan pada batch ini.

## B03F-1 checkpoint

B03F-1 telah diimplementasikan pada level source dengan staging environment,
database, bot, user, chat, package, dan static-link gates yang fail-closed; jalur
production tetap terpisah. Runner staging default dry-run dan tidak melakukan claim
atau request Telegram tanpa flag eksplisit. Evidence owner untuk test offline telah
memenuhi status `AUTOMATED TESTED` dan `LOCAL PASS — OFFLINE / NON-LIVE FOUNDATION`.
PostgreSQL B03F-2A disposable verification dan actual Telegram staging masih
BELUM.

## B03F-2 next batch

**B03F-2A — Verification first**, disposable PostgreSQL + fake Telegram only:

- production/staging claim isolation;
- JSONB staging contract;
- real `FOR UPDATE SKIP LOCKED`;
- retry cap;
- crash before marker dan crash after marker;
- exact DB boundary;
- deterministic target TOCTOU/concurrency;
- recovery behavior saat execution flags disabled;
- zero Telegram mutation.

Tidak ada corrective source change pada awal B03F-2A. Jika verification
membuktikan defect, corrective source/policy masuk **B03F-2B**. Actual Telegram
staging tetap checkpoint terpisah setelahnya. B04 tetap BELUM.

## B03F final staging happy-path checkpoint — 2026-09-12

Evidence yang dikonfirmasi owner:

- real local PostgreSQL staging database: `viralinmas_staging`;
- dedicated staging Telegram bot identity dan dedicated test user/static-link
  allowlists terverifikasi;
- canonical approval action berhasil diantrikan dan exact-one candidate
  terverifikasi;
- final preflight PASS;
- satu controlled live staging worker run menghasilkan `Processed: 1`, exit code
  `0`, dan remaining staging workers `0`;
- owner mengonfirmasi pesan Telegram diterima;
- transaction berakhir `approved`; action `completed`; `attempt_count=1`;
  `processed_at` terisi; lock fields bersih; `delivery_started_at` dan
  `delivery_checkpoint` tersedia; environment `staging` dan
  `staging_target_validated=true`;
- static access provisioning PASS; tepat satu entitlement aktif dengan expiry;
  finalize audit count `1`, audit `entitlement_count=1`, dan
  `promo_consumed=false`;
- parent `TELEGRAM_LIVE_EXECUTION`,
  `TELEGRAM_TRANSACTION_STAGING_EXECUTION_ENABLED`, dan
  `TELEGRAM_TRANSACTION_EXECUTION_ENABLED` kembali `false` setelah run.

Klasifikasi: **STAGING HAPPY-PATH E2E PASS**. Evidence ini bukan production
verification dan tidak membuktikan universal exactly-once Telegram delivery.
Optional no-resend rerun sengaja dipindahkan ke B11 — Payment regression +
Telegram E2E / retry-idempotency.
