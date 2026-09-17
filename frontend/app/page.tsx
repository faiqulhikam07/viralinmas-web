"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { PublicShell } from "@/components/public-shell";
import {
  PublicProductSummary,
  getProductList,
} from "@/lib/product-catalog";
import styles from "./page.module.css";

const COMING_SOON = [
  {
    slug: "media-bot",
    name: "Media Bot",
    description: "Otomatisasi konten dan manajemen channel media. Sedang disiapkan.",
  },
  {
    slug: "menfess-bot",
    name: "Menfess Bot",
    description: "Bot menfess anonim untuk komunitas Telegram. Sedang disiapkan.",
  },
];

export default function PublicHomePage() {
  const [products, setProducts] = useState<PublicProductSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getProductList()
      .then(setProducts)
      .catch((err: unknown) => {
        setError(
          err instanceof Error ? err.message : "Gagal memuat daftar produk.",
        );
      });
  }, []);

  return (
    <PublicShell>
      {/* ── Hero ── */}
      <section className={styles.hero}>
        <div className={styles.heroContent}>
          <div className={styles.eyebrow}>
            <span aria-hidden="true">⚡</span>
            <span>Software & Bot Automation</span>
          </div>
          <h1>Otomatisasi Telegram untuk Bisnis Membership Anda</h1>
          <p className={styles.heroSubtitle}>
            VIRALINMAS membangun bot Telegram siap pakai: kelola grup VIP,
            monetisasi channel berbayar, dan verifikasi pembayaran otomatis —
            tersedia sebagai layanan rental atau pembelian source code.
          </p>
          <div className={styles.heroActions}>
            <Link href="/products" className={styles.primaryBtn}>
              Lihat Produk
            </Link>
            <Link href="/products/payment-bot" className={styles.secondaryBtn}>
              Payment Bot Unggulan
            </Link>
          </div>
        </div>
      </section>

      {/* ── Products ── */}
      <section className={styles.section}>
        <div className={styles.sectionHeader}>
          <p>PRODUK KAMI</p>
          <h2>Solusi Bot Siap Pakai</h2>
        </div>

        {error && (
          <div className={styles.errorBox} role="alert">
            {error}
          </div>
        )}

        <div className={styles.productGrid}>
          {(products ?? []).map((product) => (
            <Link
              key={product.slug}
              href={`/products/${encodeURIComponent(product.slug)}`}
              className={styles.productCard}
            >
              <span className={styles.productBadge}>Tersedia</span>
              <h3>{product.name}</h3>
              {product.description && <p>{product.description}</p>}
              <span className={styles.cardLink}>
                Lihat detail <span aria-hidden="true">→</span>
              </span>
            </Link>
          ))}

          {products !== null &&
            COMING_SOON.map((product) => (
              <div
                key={product.slug}
                className={`${styles.productCard} ${styles.productCardSoon}`}
                aria-disabled="true"
              >
                <span className={styles.soonBadge}>Segera Hadir</span>
                <h3>{product.name}</h3>
                <p>{product.description}</p>
              </div>
            ))}

          {products === null && !error && (
            <div className={styles.loadingBox}>Memuat katalog produk...</div>
          )}
        </div>
      </section>

      {/* ── Rental vs Source ── */}
      <section className={styles.section}>
        <div className={styles.sectionHeader}>
          <p>DUA CARA MEMILIKI</p>
          <h2>Rental atau Beli Source Code</h2>
        </div>

        <div className={styles.offerGrid}>
          <div className={styles.offerCard}>
            <h3>Rental Bot</h3>
            <p>
              Anda tinggal pakai. Server, pemeliharaan, dan pembaruan dikelola
              oleh tim VIRALINMAS selama masa sewa aktif. Cocok untuk memulai
              cepat tanpa mengurus infrastruktur.
            </p>
          </div>
          <div className={styles.offerCard}>
            <h3>Beli Source Code</h3>
            <p>
              Anda menerima full source code aplikasi untuk di-hosting dan
              dikembangkan sendiri. Cocok untuk tim yang ingin kendali penuh
              atas sistem mereka.
            </p>
          </div>
        </div>
      </section>

      {/* ── Process ── */}
      <section className={styles.section}>
        <div className={styles.sectionHeader}>
          <p>CARA MEMESAN</p>
          <h2>Dari Katalog sampai Bot Live</h2>
        </div>

        <ol className={styles.stepsList}>
          <li>
            <strong>Lihat katalog</strong>
            <span>Buka halaman produk dan pelajari plan beserta fiturnya.</span>
          </li>
          <li>
            <strong>Pilih plan & offer</strong>
            <span>Tentukan plan yang sesuai kebutuhan dan pilih rental atau beli source.</span>
          </li>
          <li>
            <strong>Hubungi admin</strong>
            <span>
              Kirim pilihan Anda melalui tombol pemesanan di halaman produk —
              Anda akan diarahkan ke chat Telegram admin.
            </span>
          </li>
          <li>
            <strong>Aktivasi</strong>
            <span>Admin memandu konfigurasi sampai bot Anda online.</span>
          </li>
        </ol>
      </section>
    </PublicShell>
  );
}
