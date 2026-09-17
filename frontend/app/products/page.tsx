"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { PublicShell } from "@/components/public-shell";
import {
  PublicProductSummary,
  getProductList,
} from "@/lib/product-catalog";
import homeStyles from "../page.module.css";

export default function ProductsPage() {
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
      <section className={homeStyles.hero}>
        <div className={homeStyles.heroContent}>
          <div className={homeStyles.eyebrow}>
            <span aria-hidden="true">📦</span>
            <span>Katalog Produk</span>
          </div>
          <h1>Produk VIRALINMAS</h1>
          <p className={homeStyles.heroSubtitle}>
            Bot Telegram siap pakai untuk otomatisasi bisnis membership Anda.
            Pilih produk untuk melihat plan, fitur, dan opsi rental atau beli
            source code.
          </p>
        </div>
      </section>

      <section className={homeStyles.section}>
        {error && (
          <div className={homeStyles.errorBox} role="alert">
            {error}
          </div>
        )}

        <div className={homeStyles.productGrid}>
          {(products ?? []).map((product) => (
            <Link
              key={product.slug}
              href={`/products/${encodeURIComponent(product.slug)}`}
              className={homeStyles.productCard}
            >
              <span className={homeStyles.productBadge}>Tersedia</span>
              <h3>{product.name}</h3>
              {product.description && <p>{product.description}</p>}
              <span className={homeStyles.cardLink}>
                Lihat detail <span aria-hidden="true">→</span>
              </span>
            </Link>
          ))}

          {products !== null && products.length === 0 && !error && (
            <div className={homeStyles.loadingBox}>
              Belum ada produk yang tersedia saat ini.
            </div>
          )}

          {products === null && !error && (
            <div className={homeStyles.loadingBox}>Memuat katalog produk...</div>
          )}
        </div>
      </section>
    </PublicShell>
  );
}
