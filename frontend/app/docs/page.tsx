"use client";

import Link from "next/link";
import { PublicShell } from "@/components/public-shell";
import homeStyles from "../page.module.css";
import styles from "./page.module.css";

const SECTIONS = [
  { id: "mulai", label: "1. Mulai" },
  { id: "katalog", label: "2. Memahami Katalog" },
  { id: "rental-source", label: "3. Rental vs Beli Source" },
  { id: "demo", label: "4. Demo" },
  { id: "memesan", label: "5. Cara Memesan" },
  { id: "tautan", label: "6. Link Terkait" },
];

export default function DocsPage() {
  return (
    <PublicShell>
      <section className={homeStyles.hero}>
        <div className={homeStyles.heroContent}>
          <div className={homeStyles.eyebrow}>
            <span aria-hidden="true">📖</span>
            <span>Dokumentasi Publik</span>
          </div>
          <h1>Dokumentasi VIRALINMAS</h1>
          <p className={homeStyles.heroSubtitle}>
            Panduan calon pengguna: memahami produk, katalog, opsi rental
            dan beli source, demo, serta cara memesan. Tanpa login, tanpa
            data internal.
          </p>
        </div>
      </section>

      <section className={homeStyles.section}>
        <nav className={styles.toc} aria-label="Daftar isi dokumentasi">
          {SECTIONS.map((item) => (
            <a key={item.id} href={`#${item.id}`}>
              {item.label}
            </a>
          ))}
        </nav>

        <div className={styles.docGrid}>
          <article id="mulai" className={styles.docCard}>
            <h2>1. Mulai</h2>
            <p>
              VIRALINMAS membangun bot Telegram siap pakai untuk otomatisasi
              bisnis membership: kelola grup VIP, monetisasi channel berbayar,
              dan verifikasi pembayaran. Untuk melihat produk, buka halaman{" "}
              <Link href="/products">Produk</Link> lalu pilih salah satu
              produk untuk melihat plan, fitur, dan opsi rental atau beli
              source code.
            </p>
          </article>

          <article id="katalog" className={styles.docCard}>
            <h2>2. Memahami Katalog</h2>
            <p>Katalog tersusun dalam hierarchy berikut:</p>
            <ol>
              <li>
                <strong>Product</strong> — bot/aplikasi yang ditawarkan
                (misalnya Payment Bot).
              </li>
              <li>
                <strong>Plan</strong> — tingkatan fitur dalam satu product
                (misalnya Basic / Pro). Pilih plan sesuai kebutuhan Anda.
              </li>
              <li>
                <strong>Capability</strong> — fitur individual yang tersedia
                pada suatu plan.
              </li>
              <li>
                <strong>Offer</strong> — opsi pembelian/akses untuk plan yang
                dipilih: Rental atau Beli Source Code. Offer bukan plan baru.
              </li>
            </ol>
          </article>

          <article id="rental-source" className={styles.docCard}>
            <h2>3. Rental vs Beli Source</h2>
            <p>
              <strong>Rental</strong> adalah opsi sewa: Anda tinggal pakai
              selama masa sewa yang tertera pada opsi (contoh: Rental 30
              Hari). Server dan pemeliharaan dikelola penuh selama masa sewa.
            </p>
            <p>
              <strong>Beli Source Code</strong> adalah opsi beli putus: Anda
              menerima full source code aplikasi untuk di-hosting dan
              dikembangkan sendiri.
            </p>
            <p>
              Rental dan Beli Source adalah <strong>opsi</strong>, bukan plan.
              Harga pasti, ketersediaan, dan detail serah terima dikonfirmasi
              admin melalui chat order — website ini tidak menampilkan harga
              final.
            </p>
          </article>

          <article id="demo" className={styles.docCard}>
            <h2>4. Demo</h2>
            <p>
              Coba <Link href="/demo">halaman Demo</Link> untuk melihat
              gambaran antarmuka Payment Bot. Semua data di sana adalah{" "}
              <strong>data simulasi/dummy, tidak nyata</strong>: bukan akun
              admin, tidak melakukan pembayaran, dan tidak mengirim pesan
              Telegram apa pun.
            </p>
          </article>

          <article id="memesan" className={styles.docCard}>
            <h2>5. Cara Memesan</h2>
            <ol>
              <li>Buka halaman produk dan pelajari plan beserta fiturnya.</li>
              <li>Tentukan plan yang sesuai dan pilih rental atau beli source.</li>
              <li>
                Tekan tombol pemesanan — Anda akan diarahkan ke chat Telegram
                admin dengan pesan order yang sudah terisi otomatis.
              </li>
              <li>Admin memandu konfigurasi sampai bot Anda online.</li>
            </ol>
            <p>
              Tidak ada checkout online di website ini; pemesanan selalu
              melalui admin.
            </p>
          </article>

          <article id="tautan" className={styles.docCard}>
            <h2>6. Link Terkait</h2>
            <ul>
              <li>
                <Link href="/products">Katalog Produk</Link>
              </li>
              <li>
                <Link href="/products/payment-bot">Payment Bot</Link>
              </li>
              <li>
                <Link href="/demo">Demo (Data Simulasi)</Link>
              </li>
              <li>
                <Link href="/faq">FAQ Lengkap</Link>
              </li>
            </ul>
          </article>
        </div>
      </section>
    </PublicShell>
  );
}
