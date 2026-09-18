"use client";

import Link from "next/link";
import { useState } from "react";
import { PublicShell } from "@/components/public-shell";
import homeStyles from "../page.module.css";
import styles from "./page.module.css";

type FaqCategory = {
  id: string;
  label: string;
  items: { question: string; answer: string }[];
};

const CATEGORIES: FaqCategory[] = [
  {
    id: "umum",
    label: "Umum",
    items: [
      {
        question: "Apa itu VIRALINMAS?",
        answer:
          "VIRALINMAS membangun bot Telegram siap pakai untuk otomatisasi bisnis membership: kelola grup VIP, monetisasi channel berbayar, dan verifikasi pembayaran.",
      },
      {
        question: "Apakah harus login untuk melihat katalog/demo?",
        answer:
          "Tidak. Katalog produk, dokumentasi, FAQ, dan halaman Demo dapat dilihat publik tanpa login.",
      },
    ],
  },
  {
    id: "produk-plan",
    label: "Produk & Plan",
    items: [
      {
        question: "Apa beda product, plan, dan offer?",
        answer:
          "Product adalah bot/aplikasi yang ditawarkan. Plan adalah tingkatan fitur dalam satu product. Offer adalah opsi pembelian/akses untuk plan yang dipilih: Rental atau Beli Source Code. Offer bukan plan baru.",
      },
      {
        question: "Apakah harga di website final?",
        answer:
          "Website ini tidak menampilkan harga final. Harga pasti dan ketersediaan dikonfirmasi admin melalui chat order.",
      },
    ],
  },
  {
    id: "rental",
    label: "Rental",
    items: [
      {
        question: "Bagaimana cara kerja Rental?",
        answer:
          "Rental adalah opsi sewa: Anda tinggal pakai selama masa sewa yang tertera pada opsi (contoh: Rental 30 Hari). Server dan pemeliharaan dikelola penuh selama masa sewa.",
      },
    ],
  },
  {
    id: "beli-source",
    label: "Beli Source",
    items: [
      {
        question: "Apa yang didapat dari Beli Source Code?",
        answer:
          "Opsi beli putus: Anda menerima full source code aplikasi untuk di-hosting dan dikembangkan sendiri. Detail serah terima dikonfirmasi admin melalui chat order.",
      },
    ],
  },
  {
    id: "demo",
    label: "Demo",
    items: [
      {
        question: "Apa itu Demo?",
        answer:
          "Demo adalah gambaran antarmuka Payment Bot di halaman /demo agar calon pengguna memahami produk sebelum memesan.",
      },
      {
        question: "Apakah demo memakai data asli?",
        answer:
          "Tidak. Semua data di halaman Demo adalah data simulasi/dummy: bukan akun admin nyata, tidak melakukan pembayaran, dan tidak mengirim pesan Telegram.",
      },
    ],
  },
  {
    id: "pemesanan",
    label: "Pemesanan",
    items: [
      {
        question: "Bagaimana cara memesan?",
        answer:
          "Pilih product, plan, dan offer di halaman produk, lalu tekan tombol pemesanan. Anda akan diarahkan ke chat Telegram admin dengan pesan order yang sudah terisi otomatis. Tidak ada checkout online.",
      },
      {
        question: "Apakah dibantu setup sampai online?",
        answer:
          "Ya. Setiap sewa atau pembelian dipandu admin langkah demi langkah sampai produk Anda live.",
      },
    ],
  },
];

export default function FaqPage() {
  const [active, setActive] = useState<string>(CATEGORIES[0].id);

  const category =
    CATEGORIES.find((item) => item.id === active) ?? CATEGORIES[0];

  return (
    <PublicShell>
      <section className={homeStyles.hero}>
        <div className={homeStyles.heroContent}>
          <div className={homeStyles.eyebrow}>
            <span aria-hidden="true">❓</span>
            <span>Pertanyaan Umum</span>
          </div>
          <h1>FAQ VIRALINMAS</h1>
          <p className={homeStyles.heroSubtitle}>
            Jawaban atas pertanyaan umum seputar produk, rental, beli source,
            demo, dan pemesanan. Hal yang belum final dikonfirmasi melalui
            admin.
          </p>
        </div>
      </section>

      <section className={homeStyles.section}>
        <div className={styles.filterRow} role="group" aria-label="Kategori FAQ">
          {CATEGORIES.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setActive(item.id)}
              aria-pressed={active === item.id}
              className={
                active === item.id ? styles.filterBtnActive : styles.filterBtn
              }
            >
              {item.label}
            </button>
          ))}
        </div>

        <div className={styles.faqList}>
          {category.items.map((item) => (
            <div key={item.question} className={styles.faqCard}>
              <h3>{item.question}</h3>
              <p>{item.answer}</p>
            </div>
          ))}
        </div>

        <p className={styles.moreLinks}>
          Butuh penjelasan lebih panjang? Baca{" "}
          <Link href="/docs">Dokumentasi</Link> atau coba{" "}
          <Link href="/demo">Demo (Data Simulasi)</Link>.
        </p>
      </section>
    </PublicShell>
  );
}
