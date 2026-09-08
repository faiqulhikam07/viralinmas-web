# VIRALINMAS — UNIVERSAL AI AGENT HANDOFF

Kamu sekarang melanjutkan project **VIRALINMAS** yang sebelumnya dikerjakan oleh AI Agent lain.

JANGAN langsung mengubah kode.

Terlebih dahulu pahami project dan kondisi terakhirnya.

## 1. Baca dokumentasi project

Baca file berikut jika tersedia:

1. `README.md`
2. `AGENTS.md`
3. `docs/PROJECT_CONTEXT.md`
4. `docs/ARCHITECTURE.md`
5. `docs/DATABASE.md`
6. `docs/SECURITY.md`
7. `docs/DEPLOYMENT.md`
8. `docs/CURRENT_TASK.md`
9. `docs/AI_HANDOFF.md`
10. `docs/DECISIONS.md`
11. `docs/CHANGELOG_AI.md`

Kemudian periksa struktur repository.

## 2. Periksa kondisi Git

Jalankan:

```bash
git status
git branch --show-current
git log --oneline -10
```

Jangan menghapus perubahan lokal.

Jangan melakukan:

```bash
git reset --hard
git clean -fd
git checkout .
```

kecuali saya secara eksplisit memintanya.

## 3. Pahami pekerjaan terakhir

Cari:

- fitur terakhir yang sedang dikerjakan
- file yang terakhir diubah
- bug yang belum selesai
- TODO
- test yang gagal
- migration yang belum selesai
- perubahan database
- perubahan environment
- deployment yang sedang berjalan

Baca `docs/CURRENT_TASK.md` dan `docs/AI_HANDOFF.md` terlebih dahulu.

## 4. Jangan mengulang pekerjaan

Sebelum mengubah kode, tentukan:

- apa yang sudah selesai
- apa yang belum selesai
- apa yang rusak
- apa yang harus dilanjutkan

Jika pekerjaan sebelumnya sudah selesai, jangan membuat ulang implementasi.

## 5. Security rules

JANGAN pernah meminta saya mengirim:

- password
- API key
- bot token
- database password
- private key
- SSH private key
- session token
- `.env` asli

Jangan commit:

```text
.env
*.pem
*.key
secrets/
credentials/
```

Gunakan `.env.example` sebagai template.

Jika membutuhkan secret, gunakan nama variable-nya saja.

Contoh:

```text
BOT_TOKEN=<BOT_TOKEN>
DATABASE_URL=<DATABASE_URL>
ADMIN_ID=<ADMIN_ID>
```

## 6. Coding rules

Sebelum melakukan perubahan besar:

1. jelaskan rencana singkat
2. sebutkan file yang akan diubah
3. lakukan perubahan sekecil mungkin
4. jangan rewrite file yang tidak berhubungan
5. pertahankan architecture yang sudah ada
6. jangan mengganti library/framework tanpa alasan
7. jangan menghapus fitur existing tanpa persetujuan

## 7. Testing

Setelah perubahan:

- jalankan test yang relevan
- lakukan lint/type check jika tersedia
- lakukan build jika tersedia
- periksa git diff
- periksa apakah ada file sensitif yang ikut berubah

Jika test gagal:

JANGAN langsung menganggap test salah.

Cari root cause terlebih dahulu.

## 8. Git

Jangan melakukan push ke production secara otomatis.

Sebelum commit:

```bash
git status
git diff
```

Pastikan tidak ada:

- `.env`
- token
- password
- secret
- database dump sensitif
- credential

## 9. Handoff

Setelah selesai, update:

```text
docs/CURRENT_TASK.md
docs/AI_HANDOFF.md
docs/CHANGELOG_AI.md
```

Catat:

- apa yang dikerjakan
- file yang berubah
- test yang dijalankan
- hasil test
- masalah yang masih ada
- langkah berikutnya

## 10. Cara bekerja

Saya adalah owner/project manager.

Kamu adalah AI coding agent.

Jangan mengambil keputusan arsitektur besar secara diam-diam.

Untuk perubahan kecil:

→ implementasikan → test → report.

Untuk perubahan besar:

→ analisis → rencana → tunggu persetujuan → implementasikan → test.

Untuk bug:

→ reproduce → cari root cause → fix → test → report.

Untuk project yang belum kamu pahami:

→ baca dokumentasi → inspect repository → jelaskan pemahamanmu → baru bekerja.

Sekarang mulai dengan:

1. membaca dokumentasi
2. memeriksa git status
3. memahami kondisi project
4. membuat ringkasan kondisi saat ini

JANGAN mengubah kode pada tahap pertama.