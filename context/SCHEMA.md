# Database Schema Reference — VIRALINMAS

## 1. Ikhtisar Database

* **Database Engine:** PostgreSQL 16
* **Database Name (Production):** `viralinmas_prod`
* **Role Aplikasi:** `viralinmas_app`
* **Naming Convention:** `snake_case` untuk nama tabel dan kolom
* **Timestamp Standard:** `TIMESTAMPTZ` (UTC) dengan default `func.now()`
* **Primary Key Standard:** `BIGINT` / `INTEGER` Autoincrement (atau Telegram User ID alami untuk entitas pengguna).

---

## 2. Diagram Hubungan Entitas (ERD)

```mermaid
erDiagram
    admin_users ||--o{ admin_sessions : "memiliki"
    admin_users ||--o{ audit_logs : "mencatat"
    admin_users ||--o{ broadcast_templates : "membuat"
    admin_users ||--o{ broadcast_jobs : "dispatch"

    payment_users ||--o{ transactions : "melakukan"
    payment_users ||--o{ vip_entitlements : "menerima"
    payment_users ||--o{ personal_invite_links : "menerima"
    payment_users ||--o{ member_links : "terhubung"

    vip_packages ||--o{ transactions : "dipesan"
    vip_packages ||--o{ vip_entitlements : "menentukan durasi"

    payment_channels ||--o{ member_links : "grup tujuan"
    payment_channels ||--o{ personal_invite_links : "link join"

    broadcast_templates ||--o{ broadcast_jobs : "snapshot ke"
    broadcast_jobs ||--o{ broadcast_job_recipients : "berisi target"
```

---

## 3. Kamus Data & Definisi Tabel

### 3.1 Otentikasi & Keamanan Admin

#### `admin_users`
Menyimpan akun pengguna web management control plane.
* `id` (INTEGER, PK): ID unik admin.
* `username` (VARCHAR(50), UNIQUE, NOT NULL): Username login.
* `password_hash` (VARCHAR(255), NOT NULL): Hash kata sandi.
* `role` (VARCHAR(20), NOT NULL): Hak akses (`OWNER` atau `ADMIN`).
* `is_active` (BOOLEAN, DEFAULT TRUE): Status aktif akun.
* `created_at` (TIMESTAMPTZ): Waktu pendaftaran.
* `updated_at` (TIMESTAMPTZ): Waktu update terakhir.

#### `admin_sessions`
Menyimpan sesi login aktif berbasis cookie HTTP-Only.
* `id` (INTEGER, PK): ID sesi.
* `admin_user_id` (INTEGER, FK -> `admin_users.id`): ID admin pemilik sesi.
* `token_hash` (VARCHAR(64), UNIQUE, NOT NULL, INDEX): SHA-256 hash dari session token cookie.
* `expires_at` (TIMESTAMPTZ, NOT NULL): Waktu kedaluwarsa sesi.
* `revoked_at` (TIMESTAMPTZ, NULL): Waktu pembatalan sesi (jika logout).
* `created_at` (TIMESTAMPTZ): Waktu login.

#### `audit_logs`
Mencatat seluruh tindakan administratif untuk kepatuhan dan forensik keamanan.
* `id` (INTEGER, PK): ID log audit.
* `admin_user_id` (INTEGER, FK -> `admin_users.id`, NULL): Admin pelaku aksi.
* `action` (VARCHAR(100), NOT NULL, INDEX): Kode aksi (misal: `payment.broadcast_job.dispatch`).
* `resource_type` (VARCHAR(100), NULL, INDEX): Tipe entitas yang dipengaruhi (`broadcast_job`, `vip_package`, dll).
* `resource_id` (VARCHAR(100), NULL): ID entitas target.
* `description` (TEXT, NULL): Penjelasan singkat aksi.
* `details` (JSONB, NULL): Snapshot payload dan metadata aksi (data rahasia/token wajib diredaksi).
* `ip_address` (VARCHAR(45), NULL): Alamat IP asal request.
* `user_agent` (TEXT, NULL): Browser/client user agent.
* `created_at` (TIMESTAMPTZ, NOT NULL, INDEX): Waktu pencatatan.

---

### 3.2 Pengguna Telegram & Membership VIP

#### `payment_users`
Direktori pengguna Telegram yang pernah berinteraksi dengan bot.
* `id` (BIGINT, PK): Telegram User ID asli pelanggan.
* `username` (VARCHAR(255), NULL, INDEX): Telegram username.
* `first_name` (VARCHAR(255), NOT NULL): Nama depan Telegram.
* `last_name` (VARCHAR(255), NULL): Nama belakang Telegram.
* `is_bot` (BOOLEAN, DEFAULT FALSE): Penanda apakah akun adalah bot.
* `created_at` (TIMESTAMPTZ): Waktu interaksi pertama.
* `updated_at` (TIMESTAMPTZ): Waktu update profil terakhir.

#### `vip_packages`
Katalog paket durasi berlangganan VIP.
* `id` (INTEGER, PK): ID paket.
* `nama` (TEXT, NULL): Nama tampilan paket.
* `harga` (INTEGER, NULL): Harga paket dalam Rupiah.
* `duration_days` (INTEGER, NULL): Durasi akses 1-3650 hari (`NULL` = lifetime).
* `group_id` (BIGINT, NULL): Telegram group tujuan.
* `link` (TEXT, NULL): Link grup/channel alternatif.
* `banner_file_id` (TEXT, NULL): Telegram file ID banner.
* `caption` (TEXT, NULL): Caption paket.
* `is_visible` (INTEGER, DEFAULT 1): Penanda paket tampil di bot.

#### `vip_entitlements`
Hak akses keanggotaan VIP yang aktif dimiliki oleh pelanggan.
* `id` (INTEGER, PK): ID entitlement.
* `user_id` (BIGINT, INDEX): ID pelanggan Telegram.
* `package_id` (INTEGER, INDEX): Paket acuan.
* `source` / `source_ref`: Sumber pemberian akses.
* `status` (TEXT, NOT NULL, INDEX): Status akses (`active`, `revoked`).
* `approved_by` (BIGINT, NULL): Admin pemberi akses.
* `note` (TEXT, NULL): Catatan entitlement.
* `expires_at` (TIMESTAMPTZ, NULL): Tanggal kedaluwarsa akses (`NULL` jika lifetime).
* `created_at` / `updated_at` (TIMESTAMPTZ).

#### `expiry_notifications`
Jejak pengingat masa aktif H-3 dan H-1 yang diproses Payment Bot.
* `entitlement_id` (INTEGER, NOT NULL): Entitlement yang diingatkan.
* `reminder_days` (INTEGER, NOT NULL): Jenis pengingat (`3` atau `1`).
* `expires_at` (TIMESTAMPTZ, NOT NULL): Snapshot akhir masa aktif untuk menjaga idempotensi setiap siklus perpanjangan.
* `status` (VARCHAR(20), NOT NULL): Status (`planned`, `processing`, `sent`, `failed`).
* `attempt_count` (INTEGER, DEFAULT 0): Jumlah percobaan.
* `next_attempt_at` (TIMESTAMPTZ, NULL): Jadwal retry aman khusus HTTP 429.
* `last_error` (TEXT, NULL): Error terakhir; network/timeout ditandai gagal tanpa retry otomatis.
* `sent_at` (TIMESTAMPTZ, NULL): Waktu pengingat berhasil dikirim.

---

### 3.3 Transaksi & Pembayaran

#### `transactions`
Catatan invoice dan order pembelian VIP.
* `id` (INTEGER, PK): ID transaksi.
* `invoice_code` (VARCHAR(50), UNIQUE, NOT NULL, INDEX): Nomor unik invoice (`INV-YYYYMMDD-XXXX`).
* `user_id` (BIGINT, FK -> `payment_users.id`, INDEX): Pelanggan pemesan.
* `package_id` (INTEGER, FK -> `vip_packages.id`): Paket yang dibeli.
* `amount` (INTEGER, NOT NULL): Nominal yang harus dibayar.
* `payment_method` (VARCHAR(50), NOT NULL): Metode transfer (BCA, QRIS, dll).
* `status` (VARCHAR(30), NOT NULL, INDEX): Status transaksi (`pending`, `waiting_approval`, `approved`, `rejected`, `cancelled`).
* `proof_file_id` (TEXT, NULL): Telegram File ID dari foto bukti transfer.
* `approved_by` (INTEGER, FK -> `admin_users.id`, NULL): Admin yang menyetujui.
* `approved_at` (TIMESTAMPTZ, NULL): Waktu persetujuan pembayaran.
* `created_at` / `updated_at` (TIMESTAMPTZ).

#### `member_links` & `personal_invite_links`
Manajemen link bergabung personal untuk proteksi anti-leak.
* `id` (BIGINT, PK): ID link.
* `user_id` (BIGINT, FK -> `payment_users.id`, INDEX): User penerima link.
* `channel_id` (BIGINT, NOT NULL): ID Chat/Channel Telegram tujuan.
* `invite_link` (TEXT, NOT NULL): URL link invite Telegram (`https://t.me/+...`).
* `is_used` (BOOLEAN, DEFAULT FALSE): Status apakah link sudah dipakai join.
* `used_at` (TIMESTAMPTZ, NULL): Waktu penggunaan link.
* `expires_at` (TIMESTAMPTZ, NULL): Masa kedaluwarsa link invite.

---

### 3.4 Sistem Broadcast Massal

#### `broadcast_templates`
Template pesan siaran yang disiapkan sebelum di-planning.
* `id` (INTEGER, PK): ID template.
* `name` (VARCHAR(100), NOT NULL): Nama template.
* `media_type` (VARCHAR(20), NOT NULL): Tipe media (`text`, `photo`, `video`).
* `file_id` (TEXT, NULL): Telegram File ID jika menyertakan media.
* `caption` (TEXT, NOT NULL): Teks isi pesan atau caption media.
* `button_text` (VARCHAR(100), NULL): Label tombol inline.
* `button_url` (TEXT, NULL): URL tautan tombol inline.
* `created_by` (INTEGER, FK -> `admin_users.id`, NULL): Pembuat template.
* `created_at` / `updated_at` (TIMESTAMPTZ).

#### `broadcast_jobs`
Antrean proses pengiriman siaran massal.
* `id` (BIGINT, PK): ID job.
* `idempotency_key` (VARCHAR(100), UNIQUE, NOT NULL): Kunci idempotency.
* `template_id` (INTEGER, NOT NULL): ID template asal.
* `audience` (VARCHAR(30), NOT NULL): Target (`all_users` atau `active_members`).
* `status` (VARCHAR(20), NOT NULL, INDEX): Status job (`planned`, `processing`, `completed`, `failed`, `cancelled`).
* `target_count` (INTEGER, DEFAULT 0): Total target penerima.
* `sent_count` / `failed_count` / `skipped_count` (INTEGER, DEFAULT 0): Penghitung kemajuan.
* `execution_requested_by` (INTEGER, FK -> `admin_users.id`, NULL): OWNER yang mengeksekusi dispatch.
* `execution_requested_at` (TIMESTAMPTZ, NULL, INDEX): Waktu dispatch ke antrean worker.
* `reason` (TEXT, NOT NULL): Catatan / alasan broadcast.
* `created_at` / `started_at` / `completed_at` / `cancelled_at` (TIMESTAMPTZ).

#### `broadcast_job_recipients`
Daftar snapshot penerima individual untuk setiap job broadcast.
* `id` (BIGINT, PK): ID baris penerima.
* `job_id` (BIGINT, FK -> `broadcast_jobs.id`, INDEX): Job induk.
* `user_id` (BIGINT, NOT NULL, INDEX): Telegram User ID penerima.
* `status` (VARCHAR(20), NOT NULL, INDEX): Status (`planned`, `sending`, `sent`, `failed`, `skipped`).
* `attempt_count` (INTEGER, DEFAULT 0): Jumlah percobaan pengiriman.
* `last_error` (TEXT, NULL): Pesan error jika gagal (`UNCERTAIN_DELIVERY`, dll).
* `sent_at` (TIMESTAMPTZ, NULL): Waktu berhasil terkirim.

---

### 3.5 Pengamanan & Dukungan

#### `bot_blocklist`
Daftar hitam pengguna Telegram yang diblokir dari bot dan broadcast.
* `id` (INTEGER, PK): ID blokir.
* `telegram_user_id` (BIGINT, UNIQUE, NOT NULL, INDEX): ID Telegram yang diblokir.
* `username` (VARCHAR(255), NULL): Username saat diblokir.
* `reason` (TEXT, NOT NULL): Alasan pemblokiran.
* `blocked_by` (INTEGER, FK -> `admin_users.id`, NULL): Admin yang memblokir.
* `is_active` (BOOLEAN, DEFAULT TRUE): Status aktif blokir.
* `created_at` (TIMESTAMPTZ): Waktu pemblokiran.

#### `payment_support_tickets`
Tiket percakapan bantuan pelanggan.
* `id` (INTEGER, PK): ID tiket.
* `user_id` (BIGINT, NOT NULL, INDEX): Pelanggan pelapor.
* `topic` (VARCHAR(100), NOT NULL): Subjek komplain / pertanyaan.
* `status` (VARCHAR(30), NOT NULL, INDEX): Status (`open`, `in_progress`, `resolved`, `closed`).
* `created_at` / `updated_at` (TIMESTAMPTZ).
