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

## Identitas OWNER dan ADMIN

- Login menerima username maupun email terverifikasi. `AUTH_OWNER_EMAIL_LOGIN_ENFORCED`
  (default `false`) — saat diaktifkan operator — mewajibkan OWNER login memakai email
  yang sudah terverifikasi. Ini rollout gate, bukan default production.
- Email OWNER diverifikasi lewat token sekali pakai `secrets.token_urlsafe(48)`; hanya
  SHA-256 hash yang disimpan di `admin_auth_tokens`. Issuance baru membatalkan token
  aktif sebelumnya, TTL bounded 5–1440 menit.
- Password reset provider-neutral: request tidak membocorkan keberadaan akun, token
  single-use, dan penyelesaian mencabut seluruh session aktif admin tersebut.
- Undangan ADMIN: `invite_admin` membuat akun **inactive** dengan status `PENDING` dan
  grant permission kosong. Hanya `approve_admin_invitation` (PENDING → INVITED, OWNER-only,
  fresh re-auth, audited) lalu `activate_invited_admin` (INVITED → ACTIVE, verifikasi
  email, password minimal 12 karakter, baseline grant) yang memberi privilege. Token
  invitation tidak dapat dipakai sebagai token reset password.
- Dependency email auth fail closed saat `AUTH_EMAIL_*` belum dikonfigurasi.

## Granular permission ADMIN

- `admin_permissions` menyimpan grant exact per ADMIN; OWNER bypass tanpa baris grant.
- Setiap route ADMIN-readable legacy dipetakan ke satu permission exact secara terpusat
  dan **fail closed** bila belum dipetakan.
- Effective permission dihitung server dan dikirim pada login maupun `GET /auth/me`,
  sehingga pencabutan grant langsung berlaku tanpa menerbitkan sesi baru.
- Mutasi permission OWNER-only, fresh-re-authenticated sebelum target lookup, dan audited.

## Rate limiting login

- Counter DB-backed `admin_login_attempts`: 5 kegagalan / 5 menit per identifier IP dan
  identifier login ternormalisasi, sliding window, response login gagal generik, dan
  login sukses mereset counter. Tidak ada credential yang tersimpan.
- PostgreSQL advisory transaction lock membuat serialize check→record antar worker.
- Re-auth memakai namespace `reauth:*`; budget customer Telegram memakai namespace
  `ctlg:*` pada counter yang sama, sehingga tidak saling mengganggu.

## Fresh re-auth untuk aksi sensitif

- Satu shared guard `require_fresh_owner_password()` melindungi seluruh high-risk
  control-plane mutation Web. Session terautentikasi saja tidak cukup.
- Proof diverifikasi sebagai statement pertama endpoint, **sebelum** target lookup, agar
  keberadaan target tidak bocor. Missing proof → `422` yang menyebut `owner_password`;
  proof salah → `403` generik yang identik untuk target ada maupun tidak.
- Password yang dikirim tidak pernah disimpan, di-log, di-audit, atau diteruskan ke
  domain service: HTTP `*Request` schema memisahkan `owner_password` dari payload
  domain melalui `service_payload()`.
- UI meminta `Password OWNER saat ini`, menonaktifkan aksi saat field kosong, dan
  mengosongkan field setelah setiap percobaan.
- `operations` write API tetap OWNER-only + audited tanpa fresh re-auth karena service
  layer yang sama juga dipakai collector `scripts/run_operations_checks.py` dan Monitor
  Bot `/ack`.

## Customer Telegram passwordless identity

- Challenge login bersifat opaque (`secrets.token_urlsafe(48)`), purpose-bound ke login
  saja, TTL bounded 1–60 menit, dan hanya SHA-256 hash-nya yang disimpan.
- `telegram_user_id` hanya diterima dari proof Telegram yang sudah diverifikasi server
  (HMAC-SHA256 atas pesan kanonik method/path/key-id/timestamp/event-id/body-digest,
  perbandingan constant-time, configured `key_id` dan `bot_key`, serta jendela skew).
  Schema browser dan exchange menolak field tambahan, sehingga client tidak bisa
  mengarang identitas.
- Anti-replay: `event_id` tersimpan sebagai hash secara atomik, dan state challenge hanya
  boleh maju `PENDING → VERIFIED → CONSUMED` satu kali lewat conditional update.
- Binding customer sepenuhnya server-authoritative dari identitas terverifikasi; akun
  existing dipakai ulang, username hanya snapshot, dan customer nonaktif ditolak saat
  exchange.
- Session token dibuat server-side, hanya hash-nya disimpan, dan dikirim sebagai cookie
  `HttpOnly` `SameSite=Lax` (+`Secure` di production) dengan expiry server-authoritative.
- Empat entry point publik punya budget tak terautentikasi pada namespace `ctlg:`; seluruh
  identifier di-hash, response `429` generik, dan budget ditagih sebelum lookup apa pun.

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
