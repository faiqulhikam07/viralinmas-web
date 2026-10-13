---
name: viralinmas-safe-change
description: Gunakan untuk feature, bug, refactor, migration, integration, atau release review di repo VIRALINMAS. Menjaga fungsi lama, bukti test, dan keputusan teknis kritis tanpa ritual berlebihan.
---

# VIRALINMAS Safe Change

1. Nyatakan tujuan dan batas yang benar-benar diberikan OWNER. Beri penilaian teknis sendiri; tandai fakta, asumsi, risiko, dan keputusan produk.
2. Baca entry point dan kontrak yang terdampak. Cari caller, persistence, background job, callback/route, config, serta tests sebelum mengubah struktur.
3. Catat baseline yang relevan. Untuk refactor, buat daftar fungsi/flow yang harus tetap ada dan ukur masalah nyata: duplikasi, dead code terbukti, coupling, import cycle, SQL di handler, file yang memegang terlalu banyak tanggung jawab.
4. Pilih perubahan terkecil yang menyelesaikan tujuan. Jangan mengejar jumlah baris rendah, memecah file tanpa boundary yang jelas, atau menghapus kode hanya karena tampak tidak dipakai dari satu pencarian.
5. Pertahankan compatibility publik kecuali scope mengubahnya. Tambahkan adapter sementara bila migration bertahap lebih aman.
6. Uji berdasarkan risiko: focused dan negative tests lebih dulu; migration/concurrency/integration/platform bila terdampak; full regression sebelum merge untuk perubahan besar.
7. Pastikan exact candidate yang diuji sama dengan yang di-merge. Reconcile main terbaru dan ulangi gate yang terdampak jika candidate berubah.
8. Merge hanya bila required source gates PASS, recovery tersedia untuk perubahan data, tidak ada keputusan produk material yang belum selesai, dan dokumentasi canonical yang terdampak sudah sinkron.
9. Laporkan source dan runtime secara terpisah. Test mock membuktikan kontrak source, bukan live provider atau production.

TDD adalah alat, bukan ritual universal. Gunakan saat behavior baru atau bug regression membutuhkan kontrak executable; jangan menulis test yang hanya menyalin implementasi.
