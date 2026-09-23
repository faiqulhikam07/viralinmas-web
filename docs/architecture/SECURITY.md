# Security

## Authentication dan authorization

- Password admin di-hash melalui `pwdlib.PasswordHash.recommended()` dengan
  dependency Argon2 tersedia.
- Login membuat random URL-safe session token 48 byte.
- Database hanya menyimpan SHA-256 hash token.
- Session berlaku 12 jam, dapat direvoke, dan diperiksa pada setiap request.
- Cookie bernama `viralinmas_session`, `HttpOnly`, `SameSite=Lax`, path `/`,
  dan `Secure` pada production.
- Role aktual: `OWNER` dan `ADMIN`; endpoint memakai dependency RBAC.
- Login/logout dan tindakan administratif terkait dicatat dalam audit log.

## Secret classification

Jangan commit atau tampilkan:

- Telegram bot token;
- heartbeat, API, payment, OAuth, webhook, atau session secret;
- database URL/password production;
- SSH/private key;
- `.env` aktual;
- Telegram session/persistence;
- database dump, recovery CSV, atau data user production.

Template yang boleh dilacak:

- `.env.example`
- `backend/.env.example`
- `frontend/.env.local.example`
- `deploy/production-web.env.example`
- `deploy/production-payment.env.example`
- `deploy/split-backend.env.example`

Template harus berisi nilai kosong, local-only, atau placeholder yang jelas.

## Environment separation

- Development memakai database lokal dan execution gates off.
- Staging, jika digunakan, harus membatasi recipient melalui test/whitelist
  configuration.
- Production secret disimpan pada restricted server environment, tidak pada
  laptop umum atau repository.
- Production env files are service-separated: `shared/web.env` untuk Web/API
  runtime, `shared/payment.env` untuk Payment Bot runtime. Keduanya dapat
  merujuk ke `DATABASE_URL` PostgreSQL yang sama, tetapi tidak boleh
  berbagi satu env file.
- Production preflight mewajibkan permission environment file `600` untuk
  keduanya.
- Ketiga URL database production harus menunjuk database PostgreSQL yang sama.

## Telegram safety

- `TELEGRAM_MEMBERSHIP_EXECUTION_ENABLED`, `TELEGRAM_TRANSACTION_EXECUTION_ENABLED`, dan
  `TELEGRAM_BROADCAST_EXECUTION_ENABLED` default off.
- Broadcast memerlukan explicit OWNER dispatch.
- HTTP 429 boleh retry terjadwal.
- Timeout/network ambiguity tidak boleh automatic resend. Transaction worker menyimpan delivery-start/checkpoint dan fail-closed bila hasil delivery ambiguous.
- Expiry reminder di non-production hanya boleh menuju configured test users.
- Token web health-check dan token runtime bot harus mengidentifikasi bot yang
  sama sesuai production contract.

### Manual transaction recovery (B03C+D)

- `POST /api/v1/telegram-actions/{action_id}/transaction-recovery` memakai
  `require_owner`; tanpa login 401, ADMIN 403.
- Confirmation harus persis `RECOVER`; resolution `DELIVERED`/`NOT_DELIVERED`;
  reason 3–500 karakter setelah trim. DELIVERED wajib `telegram_message_id` dan
  `telegram_chat_id` sebagai integer positif; boolean, string, dan float ditolak.
- Request invalid menghasilkan 422; konflik action/transaction/recipient atau
  retry cap menghasilkan 409. Action/transaksi yang tidak ditemukan juga 409
  pada endpoint recovery ini.
- Service mengunci action lalu transaksi; hanya action failed/ambiguous dengan
  contract valid yang dapat direcover. Checkpoint existing tidak dapat dihapus
  lewat recovery ambiguous. Recipient dan transaction code harus cocok.
- Recovery di-flush lalu AuditLog ditambahkan dan di-commit oleh API dalam satu
  transaksi. Kegagalan audit me-rollback keduanya. Tidak ada Telegram call dari API.
- DELIVERED membuat manual delivery checkpoint dan permission satu claim
  finalisasi, termasuk saat retry cap tercapai. Claim mengonsumsi permission
  tanpa menaikkan/mereset attempt_count; worker finalize tanpa resend.
- NOT_DELIVERED tetap mengikuti retry cap. Approval kembali processing → pending;
  rejection tetap rejected dengan decision/promo finalization dipertahankan.
- `telegram_api_called` pada hasil worker adalah field legacy, bukan bukti
  panggilan pada eksekusi recovery. Test memeriksa mock client/HTTP secara langsung.
- LOCAL PASS hanya mencakup SQLite API integration dan worker regression tiruan;
  PostgreSQL locks/concurrency dan Telegram E2E tetap menunggu B03E.

## Database dan deployment

- Jangan menjalankan destructive SQL tanpa persetujuan, backup, dan rollback
  plan.
- Deployment membuat backup sebelum Alembic upgrade.
- Deployment menolak working tree tracked atau untracked yang kotor.
- API readiness harus memeriksa payload status aplikasi dan database, bukan
  HTTP 200 saja.
- TLS replacement hanya diaktifkan setelah certificate tervalidasi.
- Production deployment dijalankan manusia, bukan otomatis karena merge.

## Logs dan incident

Sebelum membagikan log, redact token, cookie, authorization header, database
credential, payment identifier, dan data pribadi. Gunakan rentang waktu dan
jumlah baris sempit.

Jika secret terpapar:

1. Hentikan penggunaan secret tersebut.
2. Rotate/revoke.
3. Cari salinan pada Git history, log, issue, dan screenshot.
4. Hapus exposure dengan prosedur yang sesuai.
5. Review access logs jika tersedia.

## Security checklist sebelum commit/push

```bash
git diff --check
git diff
git status --short
```

Pastikan hanya file sesuai scope, tidak ada `.env`, private key, database,
runtime data, credential URL, atau secret literal.

## Known unknowns

- Branch protection/ruleset repository: `TODO: NEED TO VERIFY` dari GitHub
  settings.
- Secret scanning/push protection status: `TODO: NEED TO VERIFY`.
- VPS SSH hardening dan non-root service account: `TODO: NEED TO VERIFY`.
