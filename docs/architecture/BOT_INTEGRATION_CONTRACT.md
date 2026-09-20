# Bot Integration Contract V1

**Created:** 2026-09-20
**Status:** DONE
**Latest repo checkpoint:** main @ `8b4c04f`
**Scope:** Architecture contract only — no runtime/source implementation

---

## Purpose

Definisikan contract generik agar Media/Menfess nanti dapat disiapkan menuju
Web tanpa Web menebak-nebak fitur bot.

Payment adalah reference implementation (STAGE 4).

---

## Integration Stages

| Stage | Description |
|---|---|
| **STAGE 0** | NOT READY. Bot masih berubah / PRD belum stabil. |
| **STAGE 1** | MONITORING READY. Web hanya menerima generic heartbeat, version, status, health. |
| **STAGE 2** | OBSERVABILITY READY. Tambahkan selected read-only stats/activity. |
| **STAGE 3** | CONTROL READY. Selected bot-specific settings/actions boleh dikontrol melalui Web. |
| **STAGE 4** | WEB MODULE READY. Domain bot sudah punya Web module yang matang. |

### Current Mapping

| Bot | Stage | Catatan |
|---|---|---|
| **PAYMENT** | STAGE 4 | Reference implementation. Domain Web module sudah matang. |
| **MEDIA** | STAGE 0 | Bot sedang dimatangkan. PRD final + migration readiness belum selesai. Target berikutnya ditentukan oleh project MEDIA setelah PRD + migration readiness. |
| **MENFESS** | STAGE 0 | Sama dengan MEDIA. Bot sedang dimatangkan. Target berikutnya ditentukan oleh project MENFESS setelah PRD + migration readiness. |
| **RENTAL** | PLANNING | Bukan active implementation di batch ini. |
| **SOURCE SALE** | PLANNING | Bukan active implementation di batch ini. |

---

## Boundary Classifications

### WEB-SHARED

Generic untuk semua bot. Web menyimpan dan mengelola sebagai registry integrasi.

Contoh:
- bot identity (bot_id, stable internal ID)
- bot type
- environment
- version/release
- integration status
- heartbeat / health
- last seen
- generic error/alert state

### WEB-CONTROLLED

Setting/action bot-specific yang layak dikontrol owner dari Web **setelah**
contract bot tersebut stabil (STAGE 3+).

Contoh (kategori generik, bukan final untuk bot tertentu):
- enable/disable feature
- operational setting
- approved admin action

### MONITOR-ONLY

Data yang Web hanya baca/observasi. Web **bukan authority**.

Contoh:
- runtime counters
- queue state
- activity summary
- selected statistics

### BOT-LOCAL

Tetap milik runtime bot. Tidak perlu menjadi setting Web.

Contoh:
- low-level timeout
- internal retry detail
- internal scheduler implementation
- developer-only config

### SECRET

Secret bukan setting dashboard biasa.

Contoh:
- Telegram bot token
- API key
- DB credential
- signing secret

Web/UI **tidak boleh** menampilkan raw secret setelah disimpan.
Contract hanya mendefinisikan reference/update boundary, bukan secret store baru.

---

## Generic Bot Identity

Metadata minimum generik yang disimpan Web sebagai registry:

- `bot_key` = canonical stable cross-system bot identity
- database integer `id` = internal Web database primary key
- `bot_type`
- `display_name`
- `environment`
- `integration_stage`
- `version/release`
- `status`
- `last_heartbeat_at` (implemented in V1 as `last_seen_at`)

V1 keeps the existing `last_seen_at` database/API field for compatibility.
Its semantics are specifically the timestamp of the last successfully
authenticated heartbeat accepted by Web. It is not a generic process scrape
timestamp.

Tidak ada schema DB baru yang dipaksakan di batch docs ini.

---

## Desired vs Observed

Konsep untuk mencegah Web salah mengira perubahan sudah diterapkan:

- **DESIRED** = state/config/action yang diminta Web.
- **OBSERVED** = state aktual yang dilaporkan bot.

Tidak perlu implementasi schema sekarang. Gunakan prinsip ini untuk future async control.

---

## Action Safety

| Type | Rule |
|---|---|
| **Read** | Boleh langsung melalui API/read model bila aman. |
| **Mutation/Control** | Authenticated, authorized, audited, idempotent bila relevan, destructive/high-risk harus explicit confirmation, Telegram/network action sebaiknya queue/outbox/worker jika ambiguity/retry penting. |

Payment adalah reference pattern. Jangan menyalin semua Payment implementation sebagai requirement wajib.

---

## Data Ownership

- Web Platform Core memiliki generic registry/integration metadata.
- Bot tetap authority untuk domain yang belum dimigrasikan.
- Tidak boleh ada dua authority untuk setting yang sama.
- Setting baru hanya dipindah ke Web setelah owner/source/PRD menentukan Web sebagai authority.
- Web tidak membaca/menulis database bot secara ad-hoc hanya demi integrasi.
- Integration menggunakan contract yang eksplisit.

---

## Bot Migration Readiness Checklist

Checklist generik sebelum bot boleh pindah dari STAGE 0:

- [ ] Fitur utama bot cukup stabil
- [ ] PRD bot updated
- [ ] Setting inventory tersedia
- [ ] Setiap setting diklasifikasikan: WEB-SHARED / WEB-CONTROLLED / MONITOR-ONLY / BOT-LOCAL / SECRET
- [ ] Data ownership jelas
- [ ] Stable IDs tersedia
- [ ] Health/heartbeat contract jelas
- [ ] Secret boundary jelas
- [ ] Action safety jelas
- [ ] Rollback/failure behavior jelas
- [ ] Automated tests baseline tersedia

Checklist ini nanti dipakai oleh project MEDIA dan MENFESS.

---

## NEXT

- Tunggu instruksi owner untuk menentukan project MEDIA/MENFESS migration readiness.
- Jangan mengubah Media/Menfess code.
- Jangan membuat rental/source-sale implementation.
- Jangan membuat migration, model DB, endpoint, atau frontend page.
