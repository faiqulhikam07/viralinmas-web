Saya ingin membuat sistem dokumentasi permanen untuk VIRALINMAS agar project dapat dilanjutkan oleh AI Agent mana pun dan dari komputer mana pun.

Jangan mengubah source code atau architecture project.

Tugas kamu hanya membuat/memperbaiki dokumentasi.

Buat struktur:

```text
README.md

AGENTS.md

docs/
├── PROJECT_CONTEXT.md
├── ARCHITECTURE.md
├── DATABASE.md
├── SECURITY.md
├── DEPLOYMENT.md
├── CURRENT_TASK.md
├── AI_HANDOFF.md
├── CHANGELOG_AI.md
├── DECISIONS.md
└── START_HERE.md
```

Isi file berdasarkan kondisi AKTUAL repository.

Jangan mengarang informasi yang tidak ditemukan.

Jika informasi belum diketahui, tulis:

`TODO: NEED TO VERIFY`

atau:

`UNKNOWN`

Jangan menebak.

## README.md

Buat dokumentasi umum project:

* tujuan
* fitur
* stack
* struktur
* cara menjalankan
* dokumentasi penting

## AGENTS.md

Buat aturan universal untuk semua AI Agent:

* coding
* Git
* testing
* security
* secret management
* perubahan architecture
* handoff
* prohibited actions

## PROJECT_CONTEXT.md

Dokumentasikan:

* tujuan project
* business purpose
* user
* fitur
* business logic
* status project

## ARCHITECTURE.md

Dokumentasikan architecture aktual:

* frontend
* backend
* database
* API
* services
* integrations
* deployment

## DATABASE.md

Dokumentasikan database aktual:

* database engine
* tabel
* field
* relationship
* migration
* important constraints

## SECURITY.md

Dokumentasikan:

* authentication
* authorization
* secret management
* environment variables
* production security
* deployment security

JANGAN pernah memasukkan nilai secret asli.

## DEPLOYMENT.md

Dokumentasikan:

* development
* staging jika ada
* production
* VPS
* deployment
* rollback
* backup

Jangan memasukkan credential asli.

## CURRENT_TASK.md

Buat status pekerjaan aktual berdasarkan repository.

Harus berisi:

* ACTIVE TASK
* STATUS
* LAST COMPLETED
* IN PROGRESS
* BLOCKER
* NEXT STEP

## AI_HANDOFF.md

Buat catatan untuk AI Agent berikutnya.

Harus memungkinkan agent baru memahami kondisi project tanpa membaca conversation sebelumnya.

## CHANGELOG_AI.md

Buat format riwayat pekerjaan AI.

## DECISIONS.md

Catat architecture/technical decisions yang sudah benar-benar diketahui.

## START_HERE.md

Ini sangat penting.

Buat panduan untuk saya sebagai developer ketika pindah komputer.

Harus berisi:

1. software yang diperlukan
2. cara mengecek software
3. cara clone repository
4. cara masuk folder project
5. cara install dependencies
6. cara membuat development `.env`
7. cara menjalankan project
8. cara membuka AI Agent
9. prompt onboarding
10. cara bekerja
11. cara testing
12. cara commit
13. cara push
14. cara pindah komputer
15. cara menggunakan komputer teman/warnet
16. cara membersihkan credential setelah selesai

Bedakan dengan jelas:

DEVELOPMENT SECRET

dan

PRODUCTION SECRET.

Jangan memberikan instruksi yang menyebabkan production secret disimpan di komputer umum.

Setelah semua file dibuat:

1. tampilkan daftar file
2. jelaskan fungsi masing-masing
3. cek apakah ada informasi yang belum diketahui
4. jangan mengubah source code
5. jangan commit
6. jangan push

Saya akan review dokumentasinya terlebih dahulu.
