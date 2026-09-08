# System Architecture — VIRALINMAS

## 1. High-Level Architecture Diagram

```mermaid
flowchart TB
    subgraph Clients["Clients & External Users"]
        Customer[Telegram End-User]
        Admin[Owner / Admin via Browser]
    end

    subgraph Gateway["Edge / Reverse Proxy Layer"]
        Nginx[Nginx Reverse Proxy & SSL\nviralinmas.biz.id]
    end

    subgraph AppLayer["Application Layer (PM2 Managed)"]
        Web[viralinmas-web\nNext.js 15 + TypeScript\nPort 3000]
        API[viralinmas-api\nFastAPI + Python 3.12\nPort 8000]
        Bot[payment-bot\npython-telegram-bot 20.7]
        Worker[telegram_broadcast_worker\nAsync Queue Consumer]
    end

    subgraph DataLayer["Persistence Layer"]
        Postgres[(PostgreSQL 16\nviralinmas_prod\nSingle Source of Truth)]
    end

    subgraph Telegram["External Services"]
        TGApi[Telegram Bot API\napi.telegram.org]
        VIPChannels[VIP Telegram Channels & Groups]
    end

    Customer <-->|Chat / Inline Buttons| Bot
    Admin <-->|HTTPS| Nginx
    Nginx -->|/ (Pages)| Web
    Nginx -->|/api/ (REST)| API
    Web <-->|Fetch API Client| API

    Bot <-->|SQLAlchemy / Postgres Repo| Postgres
    API <-->|SQLAlchemy 2.0 ORM| Postgres
    Worker <-->|Advisory Lock & Queue| Postgres

    Bot <-->|Telegram API Calls| TGApi
    Worker -->|Send Broadcast Messages| TGApi
    TGApi --> Customer
    TGApi --> VIPChannels
```

---

## 2. Component Breakdown

### 2.1 Telegram Bot Engine (`bot-payment`)
* **Framework:** Python 3.12, `python-telegram-bot` (v20.7+ async).
* **Entry Point:** [`main.py`](file:///c:/VIRALINMAS-DEV/bot-payment/main.py).
* **Tanggung Jawab:**
  * Menangani command (`/start`, `/menu`, `/help`, `/recoverhere`).
  * Menyajikan tombol interaktif katalog paket langganan VIP (`button_handler.py`).
  * Menerima dan memproses foto bukti transfer via `photo_handler.py`.
  * Verifikasi entitlement dan persetujuan otomatis request bergabung channel (`join_request_handler.py`).
  * Bridge repository layer PostgreSQL untuk memastikan konsistensi data dengan web.
  * Menjalankan scheduler pengingat masa aktif H-3/H-1 dari `vip_entitlements.expires_at` dengan klaim idempotent pada `expiry_notifications`.

### 2.2 Web Backend API (`viralinmas-web/backend`)
* **Framework:** FastAPI (Python 3.12), SQLAlchemy 2.0, Pydantic v2, Alembic.
* **Server:** Uvicorn (ASGI) dengan worker process.
* **Tanggung Jawab:**
  * Autentikasi sesi berbasis cookie aman (`HTTPOnly`, `SameSite=Lax`).
  * Role-Based Access Control (RBAC): Dependensi `require_owner` dan `require_admin_or_owner`.
  * Audit logging otomatis pada seluruh perubahan data sensitif.
  * REST API modul pembayaran, paket, member link, klaim, channel, dan broadcast jobs.
  * Health check standard (`/api/v1/health`) yang memverifikasi koneksi database.

### 2.3 Web Frontend (`viralinmas-web/frontend`)
* **Framework:** Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS.
* **Tanggung Jawab:**
  * Server-Side Rendering (SSR) dan Client Components untuk control plane internal.
  * Antarmuka pengguna responsif berbasis Card, Grid, dan List.
  * Dialog konfirmasi ketat untuk aksi berisiko (misal: modal dispatch broadcast).

### 2.4 Resilient Broadcast Worker (`scripts/telegram_broadcast_worker.py`)
* **Mekanisme Antrean:** PostgreSQL table-based queue (`broadcast_jobs` dan `broadcast_job_recipients`).
* **Concurrency Safety:** PostgreSQL Advisory Lock (`ADVISORY_LOCK_KEY`) dan row lock `FOR UPDATE SKIP LOCKED` sehingga worker aman dijalankan secara konkuren tanpa race condition.
* **Rate-Limiting & Retry Policy:**
  * Batas kecepatan antar pesan: 0.08 detik (12.5 msg/detik, jauh di bawah limit global Telegram 30 msg/s).
  * Auto-retry hanya untuk HTTP 429 (Rate Limit) dengan exponential backoff.
  * Error jaringan / 5xx ditandai FAILED (`UNCERTAIN_DELIVERY`) guna menghindari pesan duplikat.

---

## 3. Data Flow Workflows

### 3.1 Pembelian VIP & Provisioning Link

```mermaid
sequenceDiagram
    autonumber
    actor User as Telegram User
    participant Bot as Payment Bot
    participant DB as PostgreSQL
    actor Admin as Admin (Web UI)

    User->>Bot: Pilih Paket VIP (/start)
    Bot->>DB: Buat record Transaction (status: PENDING)
    Bot->>User: Kirim detail tagihan & QRIS/Rekening
    User->>Bot: Upload Screenshot Bukti Transfer
    Bot->>DB: Update transaksi (status: WAITING_APPROVAL)
    Bot->>Admin: Notifikasi transaksi baru di Web UI
    Admin->>DB: Approve Transaksi di Web Dashboard
    DB->>DB: Buat VipEntitlement & PersonalInviteLink unik
    Bot->>User: Kirim Personal Single-Use Invite Link
    User->>Bot: Klik link & Join Channel VIP
    Bot->>DB: Tandai link USED & record MemberLink
```

### 3.2 Safe Broadcast Dispatch Pipeline

```mermaid
sequenceDiagram
    autonumber
    actor Owner as Owner (Web UI)
    participant API as FastAPI Backend
    participant DB as PostgreSQL
    participant Worker as Broadcast Worker
    participant TG as Telegram API

    Owner->>API: Buat Broadcast Job (Template + Audience)
    API->>DB: Insert BroadcastJob (status: PLANNED, execution_requested_at: NULL)
    Note over DB: Worker TIDAK AKAN menyentuh job planned!
    Owner->>API: Klik Dispatch & Konfirmasi "SEND"
    API->>DB: Set execution_requested_at = NOW, execution_requested_by = OWNER_ID
    API->>DB: Insert AuditLog (action: payment.broadcast_job.dispatch)
    Worker->>DB: Claim next job (WHERE execution_requested_at IS NOT NULL)
    DB-->>Worker: Lock BroadcastJob & Ambil Batch Recipients
    loop Setiap Recipient
        Worker->>TG: Kirim Pesan Broadcast
        alt Berhasil
            Worker->>DB: Update Recipient status = SENT
        else Rate Limit (429)
            Worker->>Worker: Sleep sesuai Retry-After header
            Worker->>TG: Retry Kirim Pesan
        else Network Timeout / 5xx
            Worker->>DB: Update Recipient status = FAILED (UNCERTAIN_DELIVERY)
        end
    end
    Worker->>DB: Update BroadcastJob status = COMPLETED
```

---

## 4. Environment & Network Boundaries

```text
[LOCAL DEVELOPMENT]
Windows PC (C:\VIRALINMAS-DEV)
- Backend: Uvicorn on 127.0.0.1:8000
- Frontend: Next.js on 127.0.0.1:3000
- Database: Docker PostgreSQL 16 on 127.0.0.1:5432
- Telegram Send: Mocked / Disabled

[STAGING SMOKE]
Isolated SQLite in-memory pipeline with TELEGRAM_BROADCAST_STAGING_USER_IDS filter.

[PRODUCTION VPS]
Ubuntu 24.04 (103.169.206.126)
- Reverse Proxy: Nginx (Public Ports 80, 443)
- Application Services: 127.0.0.1 (Localhost Only, tidak terekspos ke internet publik)
- Database: PostgreSQL (Unix socket / 127.0.0.1:5432, password-protected)
- Secrets: File-based di /root/viralinmas/shared/ (chmod 600, restricted root only)
```
