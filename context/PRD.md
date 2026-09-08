# Product Requirements Document (PRD) — VIRALINMAS

## 1. Executive Summary

**VIRALINMAS** adalah platform otomasi bisnis dan monetisasi konten Telegram berbasis langganan (VIP/Premium Channel & Group). Platform ini menggabungkan:
1. **Telegram Front-Facing Bot (`bot-payment`)**: Bot interaktif yang melayani pelanggan secara otomatis (pembelian paket, instruksi bayar, upload bukti transfer, pembuatan personal invite link, dan penanganan tiket support).
2. **Web Control Plane (`viralinmas-web`)**: Dashboard manajemen internal untuk Owner dan Admin guna memonitor metrik bisnis, mengelola member & entitlement, memvalidasi transaksi manual, mengeksekusi aksi Telegram, dan mengirimkan pesan siaran massal (*broadcast*) yang aman.
3. **Database Terpusat (PostgreSQL)**: Sebagai *single source of truth* untuk seluruh state transaksi, pengguna, channel, dan hak akses.

---

## 2. Problem Statement & Objectives

### Masalah yang Dihadapi (Before)
* **Pengelolaan Manual Rentan Human-Error:** Admin harus memverifikasi bukti transfer satu per satu dari chat, membuat invite link manual, dan mengingat tanggal jatuh tempo langganan.
* **Kebocoran Link Akses VIP:** Link invite umum sering disebarkan (*forward/leaked*) ke pengguna yang tidak membayar.
* **Risiko Akun & Rate-Limit Telegram:** Pengiriman broadcast atau aksi massal (kick/revoke) yang tidak terkontrol memicu rate-limit (HTTP 429) atau pemblokiran bot oleh Telegram.
* **Data Tercecer & Tidak Ada Audit Trail:** State transaksi tersebar di SQLite lokal dan chat Telegram tanpa riwayat log audit tindakan admin.

### Tujuan Utama (Objectives)
1. **100% Otomasi Lifecycle VIP:** Otomatisasi pendaftaran, verifikasi, provisioning link unik, perpanjangan, dan pencabutan hak akses.
2. **Anti-Leak Personal Links:** Setiap pembeli mendapatkan satu link unik (*single-use member link*) yang terikat pada Telegram User ID-nya.
3. **Single Control Plane:** Seluruh operasional bot, channel, transaksi, dan broadcast dikendalikan terpusat melalui Web Dashboard.
4. **Resilience & Safety Gates:** Pencegahan pengiriman pesan ganda (*no duplicate retry*), isolasi lingkungan dev/staging, dan proteksi eksekusi live via dispatch gate.

---

## 3. User Personas & Roles

| Persona | Peran & Hak Akses | Kebutuhan Utama |
| :--- | :--- | :--- |
| **Owner** | Full System Authority | Akses penuh dashboard, eksekusi broadcast live, manajemen admin, konfigurasi pembayaran, audit log. |
| **Admin** | Daily Operations | Melihat overview, memvalidasi klaim manual, merespons tiket support, mengecek status member. |
| **VIP Subscriber** | End-User (Customer) | Pengalaman pemesanan mudah di Telegram, instruksi bayar jelas, akses VIP instan setelah diverifikasi, recovery mudah jika ganti akun. |

---

## 4. Core Features & Functional Epics

### Epic 1: Telegram Payment Bot Engine
* **Catalog & Package Selection:** Menampilkan pilihan durasi VIP (1 Bulan, 3 Bulan, 6 Bulan, Lifetime).
* **Payment Instructions & QRIS/Transfer:** Menyajikan detail nomor rekening/QRIS dan invoice ID unik.
* **Photo Handler (Bukti Transfer):** Menerima screenshot transfer dari user, mencatat transaksi, dan memberitahu tim admin untuk validasi.
* **Promo Code & Discount:** Validasi kupon diskon dengan limit kuota dan masa berlaku.

### Epic 2: Provisioning Akses & Personal Invite Links
* **Single-Use Invite Link:** Bot menghasilkan link Telegram unik per pengguna yang kedaluwarsa setelah dipakai.
* **Join Request Handling:** Persetujuan otomatis (*auto-approve*) bagi pengguna yang entitlement-nya masih aktif.
* **Entitlement Lifecycle:** Menghitung masa aktif (Active, Expiring Soon, Expired, Grace Period).
* **Auto-Revoke / Kick:** Menjadwalkan aksi pencabutan akses saat masa langganan berakhir.

### Epic 3: Web Management Dashboard (Control Plane)
* **Overview Analytics:** Ringkasan total revenue, member aktif, bot health, dan status sistem.
* **Transactions & Orders:** Tabel transaksi real-time dengan status (Pending, Approved, Rejected, Cancelled).
* **Manual Sales & Claims:** Fitur admin untuk memasukkan transaksi offline atau mengklaim invoice pengguna.
* **Support Ticket Inbox:** Antarmuka percakapan bantuan antara admin dan customer Telegram.
* **Bot Blocklist:** Pengelolaan daftar hitam pengguna spammer/nakal.

### Epic 4: Resilient Broadcast System & Worker
* **Broadcast Templates:** Pembuatan template pesan (teks, foto, caption, inline button).
* **Audience Targeting:** Filter penerima (`all_users` atau `active_members`), otomatis mengecualikan user di blocklist.
* **Safe Dispatch Gate (Batch 5A/5B):** Job yang dibuat berstatus `PLANNED`. Tidak otomatis dieksekusi sebelum OWNER melakukan aksi dispatch eksplisit dengan konfirmasi `"SEND"`.
* **Resilient Worker:** Menangani antrean penerima secara asinkron dengan kontrol rate-limit (0.08s), auto-retry hanya pada HTTP 429, dan pencegahan duplikasi kirim pada network error.
* **Dual Live Gate:** Proteksi live execution di staging/dev agar pesan tidak terkirim ke sembarang pengguna.

### Epic 5: Channel Recovery & Maintenance
* **Asset Discovery:** Memindai channel/grup Telegram yang dikelola bot.
* **Rejoin & Recovery:** Memulihkan kembali member VIP yang tidak sengaja keluar grup atau saat bot dimigrasi ke grup baru.

---

## 5. Non-Functional Requirements (NFR)

* **Security:** Sesi admin menggunakan cookie HTTP-only secure, hashing SHA-256/Bcrypt, role-based authorization (RBAC), dan redaksi token/secret pada audit logs.
* **Reliability:** Idempotency key pada setiap order dan broadcast dispatch untuk mencegah aksi berulang saat retry.
* **Data Integrity:** Transaksi database ACID PostgreSQL dengan row lock (`with_for_update`) pada antrean worker.
* **Performance:** Frontend Next.js SSR dengan server caching aset statis; response time backend API < 100ms.
