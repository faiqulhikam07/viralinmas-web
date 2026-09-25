# Database

## Engine dan source of truth

- Production contract: satu PostgreSQL untuk web dan Payment Bot.
- Development web: PostgreSQL 16 melalui Docker Compose.
- SQLAlchemy models: `backend/app/models/`.
- Schema history: `backend/migrations/versions/`.
- Alembic source/development head setelah COM-012:
  `c8f3d2a5e1b7` (rental entitlements), linear dari deployed baseline
  `c4a91f2e7b60` (commerce payment checkout URL).

Migration graph/source head BUKAN revision database production. Revision
runtime database tetap harus diverifikasi dengan `alembic current` per
environment; keberadaan file migration bukan bukti bahwa production sudah
di-upgrade. Owner-provided production head saat COM-011 dimulai adalah
`c4a91f2e7b60`; migration COM-011 belum dijalankan di production.

Nama database, role, host, dan credential production tidak ditetapkan di
dokumen ini. Ambil dari restricted production environment tanpa mencetak
nilainya.

## Kelompok tabel aktual

### Identity dan control

- `admin_users`
- `admin_sessions`
- `audit_logs`
- `bot_registry`
- `bot_blocklist`

### Customer commerce (terpisah dari Payment Bot `users`)

- `customers` — identitas commerce Telegram-native: `telegram_user_id`
  BigInteger unik sebagai identitas stabil, `telegram_username` snapshot
  nullable, `email` opsional non-otoritatif, tanpa password/material auth.
  Tidak ada relasi ke `users`; lookup customer tidak pernah fallback ke
  Payment Bot users.

### Commerce orders (terpisah dari Payment Bot `transactions`)

- `commerce_orders` — reference stabil `ORD-*` server-side, `customer_id`
  → `customers`, status enum (`DRAFT`/`AWAITING_PAYMENT`/`PAID`/`CANCELLED`/
  `EXPIRED`), integer IDR (`subtotal_amount`/`total_amount` server-side),
  `request_id` unik untuk idempotency. Tanpa FK ke `users`/`transactions`.
- `commerce_order_items` — snapshot komersial immutable (id + slug + nama
  product/plan/offer, tipe offer, quantity, `unit_amount`, `line_total`);
  FK RESTRICT ke katalog, CASCADE ke order. Validasi hierarki
  offer→plan→product ditegakkan di service, bukan dipercaya dari client.
- `commerce_payments` —
  attempt payment provider-neutral, FK tunggal RESTRICT ke `commerce_orders`;
  reference `PAY-*` + `request_id` unik; nominal integer IDR disalin dari order;
  status `INITIATED/PENDING/PAID/FAILED/CANCELLED/EXPIRED`; satu payment aktif
  (`INITIATED/PENDING`) per order. Tanpa FK ke Payment Bot `users`,
  `transactions`, atau `transaction_items`; provider evidence hanya dapat
  mengubah state melalui webhook canonical yang terverifikasi.
- `commerce_purchases` — satu purchase `PAID` per immutable SOURCE order item;
  terikat ke customer, order, item, canonical payment, product, plan, offer.
- `source_delivery_entitlements` — satu customer-owned `SOURCE_CODE`
  entitlement per purchase; tidak dipakai untuk RENTAL atau VIP membership.
- `rental_entitlements` — satu customer-owned `RENTAL` entitlement per purchase; opaque reference `RNT-*`, composite FK ke purchase/customer/order/item, `duration_days` 1..3650 snapshot, `starts_at` = verified `paid_at`, `expires_at` exact, effective status ACTIVE/EXPIRED tanpa scheduler.
- `source_artifact_releases` — metadata versi/artifact logical identifier,
  release timestamp, active/retired, dan optional SHA-256; tanpa ZIP/path raw.
- `source_delivery_entitlement_releases` — explicit version grant; future
  release tidak otomatis diwariskan tanpa policy update/support. Composite
  foreign keys membawa product/plan identity yang sama dari entitlement dan
  release, sehingga cross-product grant ditolak database.

COM-011 menambahkan target UNIQUE komposit pada order `(id, customer_id)`,
order item `(id, order_id)` dan identity katalog item, serta payment
`(id, order_id)`. Purchase memakai composite FK untuk membuktikan customer,
item, dan payment berasal dari order yang sama. Entitlement memakai composite
FK ke purchase untuk ownership dan commerce identity. Semua portable di SQLite
dengan `PRAGMA foreign_keys=ON` dan PostgreSQL; tidak ada subquery dalam CHECK.

### Catalog dan payment

- `products`
- `product_plans`
- `capabilities`
- `plan_capabilities`
- `product_offers`
- `users`
- `vip_packages`
- `transactions`
- `transaction_items`
- `promos`
- `promo_reservations`
- `manual_claims`
- `payment_settings`
- `payment_channels`
- `payment_vs_configs`
- `payment_support_tickets`
- `payment_bot_admins`
- `payment_runtime_state`

### Membership dan Telegram

- `vip_entitlements`
- `member_links`
- `personal_invite_links`
- `rejoin_pending`
- `telegram_actions`
- `expiry_notifications`

### Broadcast

- `broadcast_templates`
- `broadcast_jobs`
- `broadcast_job_recipients`

Gunakan nama `users`, bukan `payment_users`: beberapa dokumen lama memakai
nama konseptual yang tidak sama dengan tabel aktual.

## Relasi logis utama

```text
admin_users -> admin_sessions, audit_logs
users -> transactions, vip_entitlements, links, support, broadcast recipients
vip_packages -> transaction_items, vip_entitlements
vip_entitlements -> expiry_notifications
broadcast_templates -> broadcast_jobs -> broadcast_job_recipients
products -> plans/offers
product_plans <-> capabilities melalui plan_capabilities
```

Tidak semua relasi legacy dideklarasikan sebagai `ForeignKey` pada model.
Jangan membuat asumsi cascade atau integrity hanya dari diagram ini.

## Contract dan constraints penting

### Package duration

- `duration_days IS NULL`: lifetime.
- Nilai non-null: 1 sampai 3650.

### Active entitlement

Web:

```sql
status = 'active'
AND (expires_at IS NULL OR expires_at > current time)
```

Unique logical ownership adalah pasangan `user_id` dan `package_id`.
Expired record dapat tetap memiliki status stored `active`; gunakan effective
predicate, bukan status mentah.

### Expiry notification

- `reminder_days` hanya 1 atau 3.
- Siklus unik:
  `(entitlement_id, reminder_days, expires_at)`.
- State mencakup planned/processing/delivery_started/sent/failed sesuai
  migration dan repository.
- HTTP 429 menggunakan `next_attempt_at`; ambiguous delivery tidak di-retry
  otomatis.

### Transactions

- `transaction_code` unik jika non-empty.
- Hanya satu transaction aktif (`pending` atau `processing`) per user melalui
  partial unique index.
- `transaction_items` menjaga satu package per transaction code.

### Broadcast

- `idempotency_key` unik.
- NEW WRITE CONTRACT (P14A / PAY-023): audience job broadcast BARU hanya
  `all_users` ("Semua User Bot"), `active_members` ("Semua User / Member
  VIP"), atau `channel_group` ("Channel / Grup"). Audience `pending` dan
  `package` ditolak untuk job baru di schema dan boundary API (422).
- LEGACY READ COMPATIBILITY: historical job dengan audience `pending`
  atau `package` tetap readable dan recipient snapshot lama tetap usable.
  Historical job yang sudah memiliki `execution_requested_at` tidak diubah;
  fresh planned legacy job tanpa marker tersebut ditolak saat dispatch.
  Database yang berasal dari data historis BISA saja
  masih mengandung baris `pending`/`package`; jangan mengasumsikan
  tidak ada — dan jangan menghapus/merevisi data historis tersebut.
- Recipient memiliki `target_type` `user|chat`, nullable `user_id`/`chat_id`, dan
  CHECK exactly-one yang mewajibkan hanya satu target sesuai tipenya.
- Recipient user unik per `(job_id, user_id)` dan recipient chat unik per
  `(job_id, chat_id)`; chat menyimpan JSONB `target_snapshot`.
- Job channel/group menyimpan nullable SHA-256 `target_fingerprint` dari set
  `chat_id` canonical yang sorted/deduplicated untuk idempotency.
- Job tidak eligible diproses sebelum `execution_requested_at` terisi.

### Sessions

- Session token mentah hanya diberikan sebagai cookie.
- Database menyimpan SHA-256 hash token.
- Session mempunyai expiry dan optional revocation.

## Migration workflow

Jalankan dari folder backend:

```bash
cd backend
.venv/bin/python -m alembic current
.venv/bin/python -m alembic upgrade head
.venv/bin/python -m alembic check
```

Aturan:

1. Buat migration melalui Alembic; jangan edit schema production manual.
2. Review operasi destructive dan compatibility.
3. Production deployment membuat backup sebelum upgrade.
4. Jangan menjalankan migration development terhadap database production.
5. Model dan migration adalah authority untuk field lengkap; dokumen ini
   sengaja mencatat contract utama, bukan menggandakan seluruh column list.
