# Design System & UI/UX Guidelines — VIRALINMAS Web

## 1. Filosofi Desain

Web Control Plane **VIRALINMAS** mengadopsi prinsip desain **Clean, Focused, and Operator-First**:
* **High Information Density tanpa Bising Visual:** Menyajikan informasi status kritis (transaksi, status bot, kuota broadcast) secara langsung tanpa elemen dekoratif yang tidak perlu.
* **Safety First UX:** Aksi destruktif atau yang berisiko tinggi (seperti mengirim broadcast ke ratusan pengguna atau membatalkan langganan) memiliki penjagaan berlapis (*confirmation dialog* yang mewajibkan input teks eksplisit seperti `"SEND"` atau alasan tertulis).
* **Konsistensi Komponen:** Menggunakan sistem komponen seragam berbasis `AppShell`, Card, dan List Row di seluruh halaman.

---

## 2. Design Tokens & Warna

### 2.1 Palette Utama
* **Background Utama (`--bg`):** `#f8fafc` (Slate 50)
* **Sidebar (`--sidebar`):** `#0f172a` (Slate 900 — Deep Navy)
* **Card Surface (`--card`):** `#ffffff` (Pure White)
* **Text / Ink Utama (`--ink`):** `#0f172a` (Slate 900)
* **Text Muted (`--muted`):** `#64748b` (Slate 500)
* **Borders / Lines (`--line`):** `#e2e8f0` (Slate 200)

### 2.2 Status Badges & Indicators
| Status | Warna Teks | Warna Background | Contoh Penggunaan |
| :--- | :--- | :--- | :--- |
| **Success / Active** | `#16a34a` (Green 600) | `#dcfce7` (Green 100) | Bot Online, Member Aktif, Job Completed, Transaksi Approved |
| **Warning / Pending** | `#92400e` (Amber 800) | `#fef3c7` (Amber 100) | Menunggu Verifikasi, Status Degraded |
| **Danger / Failed** | `#b91c1c` (Red 700) | `#fee2e2` (Red 100) | Job Failed, Bot Offline, Spammer Blocklist |
| **Info / Dispatched** | `#0369a1` (Sky 700) | `#e0f2fe` (Sky 100) | Job Dispatched (Worker Queue), Link Created |
| **Neutral / Cancelled** | `#64748b` (Slate 500) | `#f1f5f9` (Slate 100) | Job Cancelled, Status Unknown |

---

## 3. Struktur Layout & Komponen Utama

### 3.1 `AppShell`
Komponen pembungkus utama seluruh halaman web internal:
* **Sidebar Kiri (Sticky):** Menampilkan Brand Logo, Nama Layanan, Menu Navigasi, dan Indikator Profil User (Owner/Admin).
* **Header / Topbar:** Menampilkan judul halaman, *eyebrow subtitle*, dan tombol logout cepat.
* **Workspace Area:** Area konten modular dengan scroll independen.

### 3.2 `Card` & `DashboardSection`
* Container data berlatar putih dengan border tipis `1px solid var(--line)` dan sudut membulat `border-radius: 12px`.
* Memiliki judul section jelas (`h2`) dan teks bantu pendukung (`.muted`).

### 3.3 `ModuleList` & `ModuleRow`
Pola layout modular pengganti tabel konvensional untuk keterbacaan tinggi di berbagai resolusi layar:
* **Sisi Kiri:** Identitas entitas (Job #ID, Nama Template, Username User, Tanggal, Status Badge).
* **Sisi Kanan (`.botActions`):** Tombol aksi spesifik (Dispatch, Cancel, Edit, Revoke).

### 3.4 Button Standards
* **Primary Button (`button`):** Tombol utama berlatar gelap (`#0f172a`), teks tebal, untuk aksi positif (Simpan, Tambah, Buat Plan).
* **Secondary Button (`.secondaryButton`):** Tombol berlatar putih dengan border halus untuk aksi alternatif (Batal, Kembali, View Details).
* **Small Button (`.smallButton`):** Tombol kompak (`min-height: 34px`, font `12px`) untuk aksi di dalam daftar baris (`moduleRow`).
* **Danger Button (`.dangerButton`):** Tombol beraksen merah untuk aksi berisiko (Hapus, Blocklist, Revoke).

---

## 4. Pola Interaksi Keamanan (Safety UX Patterns)

1. **Explicit Text Confirmation Modal:**
   Untuk aksi kritis seperti Broadcast Dispatch, aplikasi tidak menggunakan modal konfirmasi standar "Ya / Tidak". User **diwajibkan mengetikkan kata `"SEND"`** dan mengisi alasan dispatch minimal 3 karakter.
2. **Double Confirmation on Cancellation:**
   Pembatalan antrean atau aksi sensitif meminta konfirmasi alasan pembatalan yang dicatat langsung ke `AuditLog`.
3. **Optimistic Loading & Error Handling:**
   Seluruh aksi formulir menonaktifkan tombol submit selama proses berlangsung (`disabled={saving}`) untuk mencegah *double-clicking*. Jika terjadi error dari backend, pesan error spesifik ditampilkan dalam `.errorBox` merah.

---

## 4.1 Commerce payment switch UX (VIR-WEB-010)

- OWNER-only settings route: `/admin/payments/settings`; it is distinct from
  `/admin/payment/settings` which controls Payment Bot settings.
- QRIS/DANA switches show whether payment instructions are configured and
  cannot be enabled while configuration is invalid.
- Saving requires an explicit reason, typing `UBAH`, and fresh OWNER password.
  Show backend errors and successful saves clearly; disable submit while saving.
- Disabled method is hidden at customer checkout, but is also denied on the
  backend. Existing pending proof/review remains available.
- Gateway is shown only as **PARKIR/OFF**, never as a working selector.

## 5. Peta Halaman & Navigasi (Route Map)

```text
/
├── /login                                    (Login sesi Admin / Owner)
├── /                                         (Dashboard Overview & Ringkasan Metrik)
├── /analytics                                (Ringkasan analitik)
├── /payment
│   ├── /broadcast                            (Manajemen Template Siaran)
│   ├── /broadcast-jobs                       (Antrean Broadcast & Dispatch Control Plane)
│   ├── /membership-management                (Manajemen Member VIP & Entitlement)
│   ├── /package-management                   (Daftar Paket Langganan VIP)
│   ├── /packages/[id]                        (Detail / Edit Paket)
│   ├── /channels                             (Channel / Group Telegram yang Terhubung)
│   ├── /support                              (Inbox Percakapan Tiket Bantuan)
│   ├── /transactions/[id]                    (Detail Transaksi & Bukti Pembayaran)
│   ├── /users/[user_id]                      (Profil Pelanggan Telegram & Riwayat Akses)
│   ├── /manual-claims/[claim_code]           (Validasi Klaim Transaksi Manual)
│   ├── /settings                             (Pengaturan Pembayaran & Rekening)
│   └── /vs-config                            (Konfigurasi Layanan VCS)
├── /bots                                     (Registry & Health Monitor Bot Telegram)
├── /bot-blocklist                            (Daftar Pengguna yang Diblokir)
├── /admins                                   (Manajemen Akun Admin & Hak Akses)
├── /audit-logs                               (Log Audit Aktivitas Seluruh Pengguna Web)
├── /telegram-actions                         (Antrean & Histori Aksi Asinkron Telegram)
│   └── /[id]                                 (Detail aksi)
└── /store/payment-bot                        (Product catalog Payment Bot)
```
