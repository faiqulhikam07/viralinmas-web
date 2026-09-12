# VIRALINMAS — TOOLS AI DEVELOPMENT

Dokumen owner-only. Menjelaskan stack AI development, strategi model,
kebijakan executor, dan aturan operasional repository ini.

## VS Code Extensions Utama

### 1. Kilo Code

Peran: AI coding agent utama.

Tanggung jawab:
- membaca dan menganalisis repository
- implementasi backend
- targeted test
- debugging
- edit level repository

Kilo Code terhubung ke AI provider melalui 9Router.

### 2. GitHub Copilot

Peran: autocomplete dan coding ringan.

Tanggung jawab:
- inline suggestions
- edit mekanis
- bantuan frontend
- perbaikan lint/type
- tugas ringan

Copilot BUKAN executor utama untuk backend atau logika kritis.

### Tools Optional / Legacy

Cline, Roo, Continue, dan Cursor BUKAN bagian dari stack utama.
Tools ini mungkin muncul di workflow lama atau eksperimen lokal
tetapi tidak boleh didokumentasikan sebagai tools utama aktif.

---

## 9Router

9Router adalah local AI gateway yang menghubungkan Kilo Code
dengan beberapa AI provider/model melalui satu endpoint.

### Local Endpoint

```
http://localhost:20128/v1
```

### Start Command

```
9router.cmd --port 20128
```

9Router harus berjalan sebelum Kilo bisa menggunakan model
melalui gateway.

### Alur

```
Kilo Code
  -> 9Router
     -> free/fallback AI providers
```

### Connected Providers

Provider yang saat ini terhubung melalui 9Router:

- OpenCode Free
- Cline
- Cline Pass

Ketersediaan provider/model dan quota dapat berubah sewaktu-waktu.
Pantau console log 9Router dan quota tracker untuk status terkini.

### Aturan Keamanan

- JANGAN expose port 20128 ke public internet.
- JANGAN simpan API key atau provider token di repository.
- JANGAN dokumentasikan secret atau API key aktual di file manapun.

---

## Strategi Model

### Daily Coding

```
oc/mimo-v2.5-free
```

### Backend / Repository Reasoning

```
oc/nemotron-3-ultra-free
```

### Fallback

```
oc/big-pickle
```

Fallback tambahan dapat menggunakan model Cline Pass yang tersedia.

### Review Kritis

Payment integrity, concurrency, PostgreSQL locking,
migration-sensitive work, dan final security review tetap
dieskalasi ke:

- ChatGPT Sol
- Astra

---

## 9Router Combos

### vir-free-daily

Fallback order:
1. `oc/mimo-v2.5-free`
2. `oc/nemotron-3-ultra-free`
3. `oc/big-pickle`

Use cases:
- CRUD
- API standar
- tests
- docs
- service logic
- frontend work

### vir-backend-heavy

Fallback order:
1. `oc/nemotron-3-ultra-free`
2. available Cline Pass coding model
3. `oc/mimo-v2.5-free`

Use cases:
- backend audit
- workers
- repository reasoning
- debugging kompleks
- idempotency analysis

Payment integrity, concurrency-critical work, PostgreSQL locking,
migration-sensitive changes, dan final security review harus
dieskalasi ke ChatGPT Sol/Astra bila diperlukan.

Catatan: jangan mengarang nama model Cline Pass jika konfigurasi
9Router saat ini belum menetapkannya.

---

## Kebijakan Executor

| Peran | Executor |
|---|---|
| Development normal | Kilo + 9Router |
| Frontend / ringan / mekanis | Copilot |
| Technical lead / reviewer | ChatGPT Sol |
| Backend / concurrency / payment / recovery sangat sulit | Astra |

### Operasi Owner-Only

Aksi berikut adalah OWNER ONLY dan tidak boleh dilakukan
oleh AI executor tanpa instruksi eksplisit owner:

- git commit
- git push
- deploy
- akses production database
- eksekusi production Telegram
- akses VPS
- manajemen secrets

---

## Aturan One-Writer Rule

Jangan biarkan dua AI agent mengedit batch atau file set
yang sama secara bersamaan.

### Kombinasi Aman

- Kilo -> backend DAN Copilot -> frontend
- Kilo -> implementasi DAN Sol -> read-only review

### Aturan

Selesaikan satu batch sebelum executor lain menyentuh file yang sama.
