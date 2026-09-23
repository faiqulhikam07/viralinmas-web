"use client";

import Link from "next/link";
import { use, useEffect, useMemo, useState } from "react";
import { notFound } from "next/navigation";
import { PublicShell } from "@/components/public-shell";
import {
  CatalogError,
  PublicProductCatalog,
  PublicProductOffer,
  getProductCatalog,
} from "@/lib/product-catalog";
import styles from "./page.module.css";

function offerLabel(offer: PublicProductOffer): string {
  if (offer.offer_type === "rental") {
    return offer.duration_days
      ? `Rental (${offer.duration_days} Hari)`
      : "Rental";
  }
  return "Beli Source Code";
}

function formatIDR(amount: number | null | undefined): string {
  if (amount === null || amount === undefined) return "—";
  return new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency: "IDR",
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(amount);
}

export default function ProductDetailPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = use(params);
  const [catalog, setCatalog] = useState<PublicProductCatalog | null>(null);
  const [missing, setMissing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedOfferSlug, setSelectedOfferSlug] = useState<string | null>(null);

  useEffect(() => {
    getProductCatalog(slug)
      .then((data) => {
        setCatalog(data);
        const firstPlan = data.plans[0];
        if (firstPlan && firstPlan.offers[0]) {
          setSelectedOfferSlug(firstPlan.offers[0].slug);
        }
      })
      .catch((err: unknown) => {
        if (err instanceof CatalogError && err.status === 404) {
          setMissing(true);
          return;
        }
        setError(
          err instanceof Error ? err.message : "Gagal memuat katalog produk.",
        );
      });
  }, [slug]);

  const selected = useMemo(() => {
    if (!catalog || !selectedOfferSlug) return null;

    for (const plan of catalog.plans) {
      const offer = plan.offers.find((item) => item.slug === selectedOfferSlug);
      if (offer) {
        return { plan, offer };
      }
    }
    return null;
  }, [catalog, selectedOfferSlug]);

  // Pre-filled Telegram order message
  const telegramMessage = useMemo(() => {
    if (!catalog || !selected) return "";
    const text = `Halo Admin VIRALINMAS, saya tertarik untuk order:
Produk: ${catalog.name}
Plan: ${selected.plan.name}
Paket: ${offerLabel(selected.offer)}
Harga: ${formatIDR(selected.offer.price)}
Mohon informasi ketersediaan & cara aktivasi. Terima kasih!`;
    return encodeURIComponent(text);
  }, [catalog, selected]);

  if (missing) {
    notFound();
  }

  if (error) {
    return (
      <PublicShell>
        <main className={styles.statePage}>
          <strong style={{ color: "#f87171" }}>Katalog tidak dapat dimuat.</strong>
          <span>{error}</span>
        </main>
      </PublicShell>
    );
  }

  if (!catalog) {
    return (
      <PublicShell>
        <main className={styles.statePage}>
          <div style={{ fontSize: "24px" }} aria-hidden="true">⏳</div>
          <span>Memuat katalog produk VIRALINMAS...</span>
        </main>
      </PublicShell>
    );
  }

  return (
    <PublicShell>
      <div className={styles.page}>
        {/* ── Hero Section ── */}
        <section className={styles.hero}>
          <div className={styles.heroContent}>
            <div className={styles.eyebrow}>
              <span aria-hidden="true">⚡</span>
              <span>{catalog.name}</span>
            </div>

            <h1>{catalog.name}</h1>

            {catalog.description && (
              <p className={styles.heroSubtitle}>{catalog.description}</p>
            )}

            {/* ── Trust Benefits ── */}
            <div className={styles.trustGrid}>
              <div className={styles.trustItem}>
                <span className={styles.trustIcon} aria-hidden="true">🧩</span>
                <div>
                  <strong>Plan Bertingkat</strong>
                  <span>Pilih fitur sesuai kebutuhan</span>
                </div>
              </div>

              <div className={styles.trustItem}>
                <span className={styles.trustIcon} aria-hidden="true">💳</span>
                <div>
                  <strong>Pembayaran Terverifikasi</strong>
                  <span>Status diverifikasi oleh server</span>
                </div>
              </div>

              <div className={styles.trustItem}>
                <span className={styles.trustIcon} aria-hidden="true">🔁</span>
                <div>
                  <strong>Rental atau Source</strong>
                  <span>Sewa bulanan atau beli putus</span>
                </div>
              </div>

              <div className={styles.trustItem}>
                <span className={styles.trustIcon} aria-hidden="true">🤝</span>
                <div>
                  <strong>Didampingi Admin</strong>
                  <span>Dipandu sampai produk live</span>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* ── Plans Section ── */}
        <main className={styles.plansSection}>
          <div className={styles.sectionHeader}>
            <p>PILIHAN PAKET</p>
            <h2>Pilih Plan Sesuai Kebutuhan Anda</h2>
            <span>Tersedia sistem sewa atau beli kepemilikan source code.</span>
          </div>

          {/* ── Offer Explainer: plan tetap plan, rental/source adalah opsi ── */}
          <section className={styles.offerExplainer} aria-label="Jenis opsi pembelian">
            <div className={styles.offerExplainerCard}>
              <h4>🔑 Rental — Sewa Pakai</h4>
              <p>
                Opsi sewa: Anda tinggal pakai selama masa sewa yang tertera
                pada opsi (contoh: Rental 30 Hari). Server dan pemeliharaan
                dikelola penuh selama masa sewa. Harga & ketersediaan pasti
                ditampilkan dari katalog VIRALINMAS.
              </p>
            </div>
            <div className={styles.offerExplainerCard}>
              <h4>📦 Beli Source Code — Kepemilikan</h4>
              <p>
                Opsi beli putus: Anda menerima full source code untuk
                di-hosting dan dikembangkan sendiri. Detail lisensi & serah
                terima dikonfirmasi admin via chat order.
              </p>
            </div>
            <p className={styles.offerExplainerNote}>
              Rental dan Beli Source adalah <strong>opsi pembelian/akses</strong>,
              bukan plan baru. Pilih plan dulu, lalu pilih opsinya.
            </p>
          </section>

          <div className={styles.planGrid}>
            {catalog.plans.map((plan) => {
              const isPlanSelected = selected?.plan.code === plan.code;

              return (
                <article
                  key={plan.code}
                  className={`${styles.planCard} ${isPlanSelected ? styles.planCardHighlighted : ""}`}
                >
                  <div className={styles.planHeader}>
                    <span className={styles.planCode}>{plan.code} PLAN</span>
                    <h3>{plan.name}</h3>
                    {plan.description && (
                      <p className={styles.planDescription}>{plan.description}</p>
                    )}
                  </div>

                  {/* ── Offer Selector (opsi pembelian/akses, bukan plan) ── */}
                  <div className={styles.offerList}>
                    <span className={styles.offerListLabel}>
                      Opsi pembelian/akses untuk plan {plan.name}:
                    </span>
                    {plan.offers.map((offer) => {
                      const isSelected = selectedOfferSlug === offer.slug;
                      return (
                        <button
                          key={offer.slug}
                          type="button"
                          className={`${styles.offerBtn} ${isSelected ? styles.offerBtnSelected : ""}`}
                          onClick={() => setSelectedOfferSlug(offer.slug)}
                        >
                          <div className={styles.offerBtnContent}>
                            <span className={styles.offerTitle}>{offerLabel(offer)}</span>
                            <span className={styles.offerPrice}>{formatIDR(offer.price)}</span>
                          </div>
                          <span className={styles.offerTag}>
                            {isSelected ? "✓ Terpilih" : "Pilih Opsi"}
                          </span>
                        </button>
                      );
                    })}
                  </div>

                  {/* ── Feature Capabilities ── */}
                  <div className={styles.capabilityHeader}>
                    <span>Daftar Fitur Unggulan</span>
                    <span>{plan.capabilities.length} Fitur</span>
                  </div>

                  <div className={styles.capabilityList}>
                    {plan.capabilities.slice(0, 10).map((cap) => (
                      <div key={cap.key} className={styles.capabilityItem}>
                        <span className={styles.checkIcon} aria-hidden="true">✓</span>
                        <span>
                          {cap.name}
                          <small className={styles.capabilityCategory}>({cap.category})</small>
                        </span>
                      </div>
                    ))}
                    {plan.capabilities.length > 10 && (
                      <div style={{ color: "#64748b", fontSize: "11px", paddingTop: "4px" }}>
                        + {plan.capabilities.length - 10} fitur pendukung lainnya...
                      </div>
                    )}
                  </div>
                </article>
              );
            })}
          </div>

          {/* ── Policy / Terms Section ── */}
          <section className={styles.policySection} aria-labelledby="policy-heading">
            <div className={styles.sectionHeader}>
              <p>KEBIJAKAN & SYARAT</p>
              <h2 id="policy-heading">Kebijakan Rental & Beli Source Code</h2>
            </div>

            <div className={styles.policyGrid}>
              <article className={styles.policyCard}>
                <h3 className={styles.policyTitle}>📋 Kebijakan Rental</h3>
                <ul className={styles.policyList}>
                  <li>Masa aktif 30 hari sejak aktivasi</li>
                  <li>Setup awal gratis</li>
                  <li>Hosting termasuk selama rental</li>
                  <li>Support teknis selama masa rental</li>
                  <li>Laporan kendala dapat dikirim 24/7</li>
                  <li>Penanganan sesuai prioritas dan tingkat kendala</li>
                  <li>Bug dari sistem termasuk support</li>
                  <li>Custom feature/request dikenakan biaya terpisah</li>
                  <li>Layanan dapat dinonaktifkan setelah masa rental berakhir sampai diperpanjang</li>
                </ul>
              </article>

              <article className={styles.policyCard}>
                <h3 className={styles.policyTitle}>📦 Kebijakan Source Code</h3>
                <ul className={styles.policyList}>
                  <li>Sekali bayar, kepemilikan penuh</li>
                  <li>Source code diberikan kepada pembeli</li>
                  <li>Dapat digunakan tanpa batas untuk project/bot milik pembeli</li>
                  <li>Boleh dimodifikasi untuk kebutuhan sendiri</li>
                  <li>Dilarang menjual ulang, membagikan, atau mendistribusikan source asli</li>
                  <li>Dilarang menjadikan source VIRALINMAS sebagai template/source untuk dijual kembali</li>
                  <li>Support 14 hari setelah pembayaran</li>
                  <li>Support mencakup instalasi, konfigurasi dasar, dan bug source yang diterima</li>
                  <li>Custom feature/modifikasi baru tidak termasuk support gratis</li>
                  <li>Update lanjutan berbayar sesuai tingkat perubahan</li>
                </ul>
              </article>
            </div>
          </section>

          {/* ── FAQ Section ── */}
          <section className={styles.faqSection}>
            <div className={styles.sectionHeader}>
              <p>BANTUAN & INFORMASI</p>
              <h2>Pertanyaan yang Sering Diajukan</h2>
            </div>

            <div className={styles.faqGrid}>
              <div className={styles.faqCard}>
                <h4>Apa bedanya Rental vs Beli Source Code?</h4>
                <p>
                  <strong>Rental</strong>: Anda tinggal pakai, server dan pemeliharaan dikelola penuh selama masa sewa.
                  <br />
                  <strong>Beli Source</strong>: Anda mendapatkan full source code aplikasi untuk di-hosting dan dikembangkan sendiri.
                </p>
              </div>

              <div className={styles.faqCard}>
                <h4>Bagaimana cara memesan?</h4>
                <p>
                  Pilih plan dan opsi di atas, lalu lanjut ke Checkout. Masuk dengan Telegram agar pesanan dan status pembayaran hanya dapat dilihat oleh Anda.
                </p>
              </div>

              <div className={styles.faqCard}>
                <h4>Apakah dibantu setup sampai online?</h4>
                <p>
                  Ya. Setiap sewa atau pembelian akan dipandu langkah demi langkah sampai produk Anda live.
                </p>
              </div>

              <div className={styles.faqCard}>
                <h4>Berapa lama masa support gratis untuk Beli Source?</h4>
                <p>
                  14 hari setelah pembayaran, mencakup instalasi, konfigurasi dasar, dan bug source yang diterima.
                </p>
              </div>

              <div className={styles.faqCard}>
                <h4>Apakah rental bisa diperpanjang?</h4>
                <p>
                  Ya. Layanan rental dapat diperpanjang sebelum masa aktif berakhir dengan menghubungi admin.
                </p>
              </div>

              <div className={styles.faqCard}>
                <h4>Bisakah source code dimodifikasi?</h4>
                <p>
                  Ya, source code boleh dimodifikasi untuk kebutuhan sendiri. Namun dilarang menjual ulang atau mendistribusikan source asli.
                </p>
              </div>
            </div>
            <div className={styles.faqMore}>
              <Link href="/faq">Lihat FAQ lengkap →</Link>
            </div>
          </section>
        </main>

        {/* ── Sticky Selection / Order Bar ── */}
        {selected && (
          <aside className={styles.selectionBar}>
            <div className={styles.selectionInfo}>
              <span>PAKET YANG ANDA PILIH</span>
              <strong>
                {selected.plan.name} Plan · {offerLabel(selected.offer)}
              </strong>
              <span className={styles.selectionPrice}>{formatIDR(selected.offer.price)}</span>
            </div>

            <div className={styles.selectionActions}>
              {selected.offer.price !== null && (
                <Link
                  href={`/checkout/${encodeURIComponent(slug)}?offer=${encodeURIComponent(selected.offer.slug)}`}
                  className={styles.orderBtn}
                >
                  <span>Lanjut ke Checkout</span>
                  <span aria-hidden="true">→</span>
                </Link>
              )}
              <a
                href={`https://t.me/masvir?text=${telegramMessage}`}
                target="_blank"
                rel="noopener noreferrer"
                className={styles.orderBtn}
              >
                <span>Hubungi Admin</span>
                <span aria-hidden="true">💬</span>
              </a>
              {slug === "payment-bot" && (
                <Link href="/demo" className={styles.demoBtn}>
                  <span>Lihat Demo (Data Simulasi)</span>
                  <span aria-hidden="true">🧪</span>
                </Link>
              )}
            </div>
          </aside>
        )}
      </div>
    </PublicShell>
  );
}
