---
name: viralinmas-ui-quality
description: Gunakan ketika task mengubah UI Telegram atau WEB, termasuk tombol, caption, navigasi, form, dashboard, dan visual. Menjaga alur sederhana, nyata, konsisten, dan mudah dipahami.
---

# VIRALINMAS UI Quality

1. Ikuti jalur handler/route yang benar-benar dipakai, bukan hanya builder yang tampak terkait. Petakan role, parent page, callback, stale/double tap, error, empty, loading, dan back/cancel state.
2. Setiap tombol harus punya aksi berguna, authorization yang benar, feedback cepat, dan tujuan kembali yang kontekstual. Jangan biarkan tombol inert, duplikat, salah role, atau membuka pesan baru tanpa alasan.
3. Gunakan edit-in-place untuk alur text-to-text bila platform memungkinkan. Untuk transisi media, gunakan replacement aman sesuai kontrak repo dan lindungi pesan workflow penting.
4. Caption menjelaskan konteks, aturan wajib, akibat aksi, dan langkah berikutnya pada titik user membutuhkannya. Jangan menyembunyikan aturan penting hanya di halaman terpisah.
5. Kurangi pilihan yang tidak relevan bagi role/state saat ini. Kompleksitas internal tidak boleh dipindahkan ke USER/OWNER sebagai menu panjang tanpa hierarki.
6. Jangan membuat data, statistik, link, badge, atau status palsu. State unavailable/unknown harus jujur dan aman.
7. Pertahankan accessibility, keterbacaan mobile, konsistensi istilah, semantic media, dan privacy. Gradient, card, shadow, emoji, dan animasi boleh dipakai bila punya fungsi dan konsisten dengan brand.
8. Verifikasi keyboard/callback/route nyata, role matrix, back chain, repeated navigation, duplicate send/delete, legacy path, dan regression flow utama.
9. Redesign besar memerlukan tujuan produk yang jelas. Refactor UI dalam scope boleh merapikan struktur tanpa mengubah perilaku bisnis.

## WEB dan prinsip Antislop (referensi, bukan skill tambahan)

WEB lama tetap menjadi referensi UI, bukan tujuan implementasi refactor. Untuk WEB NEXT gunakan brand/arah produk WEB NEXT. Prinsip Antislop yang berguna: desain mesti punya fungsi nyata, hierarki jelas, copy tidak generik, status loading/empty/error masuk akal, aksesibilitas, responsive mobile, dan jangan mengarang konten atau data. Jangan memaksakan wizard atau instalasi skill baru hanya untuk menggunakan prinsip-prinsip tersebut. Tidak semua aturan UX Telegram relevan untuk halaman WEB.
