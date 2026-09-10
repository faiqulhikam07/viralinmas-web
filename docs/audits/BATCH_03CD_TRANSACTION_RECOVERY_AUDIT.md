# B03C+D — Manual Transaction Recovery + OWNER API

Tanggal: 2026-09-10. Status: **CODED / LOCAL PASS (automated)**.
Checkpoint owner pending; belum staging/production verified, belum commit/push.

## Scope dan baseline

Repository aktif `C:\dev-vir\viralinmas-web`, branch `main`, HEAD `11c8e86`.
B03A (`3d5cefa`) dan B03B (`11c8e86`) sudah DONE + PUSHED menurut handoff owner;
kedua commit tersedia lokal, remote tidak diperiksa. Lima perubahan lokal
handoff dipertahankan. Tidak ada perubahan di payment-bot/refactor-bot.

Batch ini meninjau implementasi manual recovery, menambahkan test HTTP/API dan
transaksi database lokal, memperketat validasi request, serta menyinkronkan docs.
Tidak mengubah model database, migration, framework, dependency manifest,
frontend, atau production execution gates.

## Hasil review dan perbaikan

- Endpoint `POST /api/v1/telegram-actions/{action_id}/transaction-recovery`
  memakai `require_owner`. OWNER dapat melakukan kedua resolution; ADMIN 403,
  tanpa login 401, tanpa mutation action/transaksi/audit.
- Confirmation exact `RECOVER`; reason wajib 3–500 karakter setelah trim;
  resolution exact `DELIVERED` atau `NOT_DELIVERED`.
- Bug request coercion: schema awal menerima boolean/string/integral float
  sebagai integer sebelum validasi service. ID sekarang strict positive integer.
  Missing identity DELIVERED dan whitespace-only reason sekarang ditolak di
  request boundary dengan 422. Identity chat yang valid secara bentuk tetapi
  bukan penerima transaksi tetap konflik 409.
- Service memvalidasi action type/bot/contract/execution metadata, failed dan
  ambiguous status, transaction ID/code/user/status, serta penerima. Existing
  checkpoint tidak boleh dihapus melalui ambiguous recovery.
- Service hanya flush; API menambahkan audit lalu commit keduanya. Test
  mengamati status recovery yang sudah berubah di database sebelum INSERT audit
  sengaja digagalkan, kemudian membuktikan status/payload/result/transaction dan
  audit kembali ke keadaan semula, termasuk melalui Session baru.
- Audit menyimpan actor, action, resource/action ID, resolution, reason,
  dan penanda manual recovery. History mempertahankan status sebelumnya,
  resolution, actor, reason, timestamp, attempt_count, dan previous result.
- DELIVERED menyimpan manual checkpoint dan `manual_finalization_pending`.
  Satu claim dapat melewati retry cap untuk finalisasi saja; permission
  dikonsumsi tanpa mengubah attempt_count. Approval dan rejection finalize tanpa
  pemanggilan mock client; approval snapshot divalidasi lagi sebelum finalisasi.
- NOT_DELIVERED menghapus delivery marker dan tidak mereset retry budget.
  Approval processing kembali pending; rejection tetap rejected dengan
  `decision_finalized` dan promo dipertahankan.
- Endpoint tidak memanggil Telegram. Test memblokir dan memeriksa client request
  serta HTTP transport sync/async. `telegram_api_called` legacy pada hasil worker
  tidak dipakai sebagai bukti ada/tidaknya panggilan recovery.

## Verifikasi aktual

| Level | Hasil |
|---|---|
| CODED | PASS — implementasi, review, dan validasi request lokal |
| API integration lokal | 47 passed, 3 warnings, 6.02s |
| Transaction + related regression | 139 passed, 3 warnings, 6.11s |
| LOCAL PASS | Automated saja; 139 mencakup 47 API baru + 46 transaction existing + 46 related |
| Diff whitespace | `git diff --check` PASS |
| PostgreSQL / E2E-STAGING | BELUM — JSONB execution, locks, concurrency belum dibuktikan |
| PRODUCTION | BELUM — tidak diakses |

Percobaan awal: 46 existing tests passed, 47 API fixture errors. Penyebab:
blokir socket pada fixture ikut memblokir socketpair internal asyncio Windows.
Fixture diperbaiki memakai blokir HTTP transport; semua 47 API tests kemudian
lulus, tanpa menghapus atau melemahkan assertion recovery.

Warning final: Pydantic `Field(env=...)`, Starlette TestClient/httpx deprecation,
dan anyio BlockingPortal alias deprecation. Tidak diperbaiki di batch ini.
Warning Git CRLF→LF masih dapat muncul; diff-check tetap lulus.

### Environment dan command

Virtualenv BE-DEV lama tidak ditemukan di kedua salinan project yang diperiksa.
Dibuat `backend/.venv` memakai Python 3.12 dengan `--system-site-packages` agar
memakai dependency lokal yang tersedia tanpa download. Dependency manifest tidak
berubah; hasil ini belum membuktikan virtualenv bersih/reproducible. `.venv`
diabaikan Git. Tidak membuka atau mencetak `.env` aktual.

Dari `backend/`, Windows PowerShell:

```powershell
$env:APP_ENV='test'
$env:DATABASE_URL='sqlite+pysqlite:///:memory:'
$env:TELEGRAM_LIVE_EXECUTION='false'
$env:TELEGRAM_TRANSACTION_EXECUTION_ENABLED='false'
$env:TELEGRAM_MEMBERSHIP_EXECUTION_ENABLED='false'
$env:TELEGRAM_BROADCAST_EXECUTION_ENABLED='false'
$env:TELEGRAM_HEALTHCHECK_ENABLED='false'
.\.venv\Scripts\python.exe -m pytest tests/test_payment_transaction_recovery_api.py -q -x --tb=short
.\.venv\Scripts\python.exe -m pytest tests/test_payment_transaction_recovery_api.py tests/test_payment_transaction_worker_batch2.py tests/test_payment_transaction_decision_service.py tests/test_payment_transaction_recovery_regression.py tests/test_payment_membership_outbox_policy.py tests/test_payment_membership_expiry.py tests/test_expiry_contract.py tests/test_telegram_membership_production_service.py tests/test_telegram_broadcast_client.py tests/test_broadcast_dispatch_api.py -q --tb=short
```

`environment=production` pada fixture action hanyalah metadata contract sintetis,
bukan runtime aplikasi/database production. Engine test selalu SQLite in-memory.
Test API memakai model/service asli, salinan DDL disesuaikan JSONB → JSON khusus
SQLite. OWNER/ADMIN memakai stub `get_current_admin`, `require_owner` tetap asli;
unauthenticated memakai dependency auth asli. Login/session roundtrip bukan
bagian dari klaim integration ini.

Full backend suite, frontend lint/build, dan Alembic check tidak dijalankan:
suite area terdampak telah lulus; tidak ada frontend/model/migration change dan
tidak tersedia PostgreSQL disposable untuk migration check yang bermakna.

## File berubah dan dampak API

Perubahan handoff yang ditinjau/dipertahankan:

- `backend/app/api/v1/telegram_actions.py`: OWNER recovery endpoint + atomic audit.
- `backend/app/schemas/telegram_action.py`: request recovery; ditambah strict ID,
  trim reason, dan required identity DELIVERED pada batch ini.
- `backend/app/services/payment_transaction_worker_service.py`: recovery,
  finalization permission claim, approval snapshot validation.
- `backend/tests/test_payment_transaction_worker_batch2.py`: test handoff dipertahankan.
- `backend/tests/test_payment_transaction_recovery_regression.py`: 17 test handoff dipertahankan.

Tambahan batch ini:

- `backend/tests/test_payment_transaction_recovery_api.py`: 47 kasus HTTP/API,
  mutation/rollback persistence, dan larangan Telegram/HTTP.
- `README.md`, `docs/project/CURRENT_TASK.md`,
  `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`, `docs/project/MIGRATION_PARITY.md`,
  `docs/architecture/SECURITY.md`, dan audit ini.

API: tambahan POST recovery, response standard TelegramActionData; 401/403 auth,
422 request invalid, 409 recovery conflict (termasuk action/transaction missing),
500 kegagalan tak terduga dengan rollback sebelum commit. Tidak ada migration.

## Risiko tersisa / next step B03E

- Eksekusi JSONB claim, row locks, concurrency, retry cap, dan crash recovery
  harus diuji pada PostgreSQL disposable; fake DB regression tidak membuktikannya.
- Crash setelah permission finalisasi dikonsumsi, terutama pada retry cap,
  memerlukan verifikasi/runbook B03E; jangan menganggap permission dapat dipakai ulang.
- DELIVERED merupakan pernyataan verifikasi owner; API tidak memverifikasi bukti
  pesan langsung ke Telegram. Recipient/ID validation bukan bukti delivery live.
- Owner recovery UI, login/session roundtrip, dan Telegram E2E belum diverifikasi.
- Dedicated test bot/user/group dan checkpoint owner wajib sebelum Telegram live.
  Jangan melemahkan production safety gates untuk membuat staging berjalan.

## Rekap checkpoint

- **SUDAH:** review lima file handoff, perbaikan validasi, 47 API tests baru,
  139 related tests lulus, dokumentasi diperbarui, diff-check clean.
- **PROSES:** checkpoint owner B03C+D; keseluruhan B03 masih IN PROGRESS.
- **BELUM:** B03E PostgreSQL/staging/Telegram E2E, production verification,
  commit/push. Git tetap `main` pada `11c8e86`; tidak ada staging Git.
