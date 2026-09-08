"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  getPaymentBotCatalog,
  PublicProductCatalog,
  PublicProductOffer,
} from "@/lib/product-catalog";
import styles from "./page.module.css";

function offerLabel(offer: PublicProductOffer): string {
  if (offer.offer_type === "rental") {
    return offer.duration_days
      ? `Rental (${offer.duration_days} Hari)`
      : "Rental Bulanan";
  }
  return "Beli Source Code";
}

export default function PaymentBotStorePage() {
  const [catalog, setCatalog] = useState<PublicProductCatalog | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedOfferSlug, setSelectedOfferSlug] = useState<string | null>("payment-bot-pro-rental");

  useEffect(() => {
    getPaymentBotCatalog()
      .then((data) => {
        setCatalog(data);
        // Default select pro rental if exists
        const proPlan = data.plans.find((p) => p.code === "PRO") ?? data.plans[0];
        if (proPlan && proPlan.offers[0]) {
          setSelectedOfferSlug(proPlan.offers[0].slug);
        }
      })
      .catch((err: unknown) => {
        setError(
          err instanceof Error
            ? err.message
            : "Gagal memuat katalog bot.",
        );
      });
  }, []);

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
    if (!selected) return "";
    const text = `Halo Admin VIRALINMAS, saya tertarik untuk order:
Plan: ${selected.plan.name}
Paket: ${offerLabel(selected.offer)}
Mohon informasi ketersediaan & cara aktivasi. Terima kasih!`;
    return encodeURIComponent(text);
  }, [selected]);

  if (error) {
    return (
      <main className={styles.statePage}>
        <strong style={{ color: "#f87171" }}>Katalog tidak dapat dimuat.</strong>
        <span>{error}</span>
        <Link href="/login" style={{ color: "#3b82f6", textDecoration: "underline", marginTop: "10px" }}>
          Kembali ke Halaman Login
        </Link>
      </main>
    );
  }

  if (!catalog) {
    return (
      <main className={styles.statePage}>
        <div style={{ fontSize: "24px" }}>⏳</div>
        <span>Memuat katalog Sewa & Beli Bot VIRALINMAS...</span>
      </main>
    );
  }

  return (
    <div className={styles.page}>
      {/* ── Public Standalone Navbar ── */}
      <header className={styles.navbar}>
        <div className={styles.brandLogo}>
          <span className={styles.brandIcon}>V</span>
          <div>
            <strong>VIRALINMAS STORE</strong>
            <span className={styles.brandSub}>Telegram Bot Automation</span>
          </div>
        </div>

        <nav className={styles.navLinks}>
          <Link href="/login" className={styles.adminLink}>
            <span>Portal Admin / Owner</span>
            <span>→</span>
          </Link>
        </nav>
      </header>

      {/* ── Hero Section ── */}
      <section className={styles.hero}>
        <div className={styles.heroContent}>
          <div className={styles.eyebrow}>
            <span>⚡</span>
            <span>TELEGRAM AUTOMATION & MEMBERSHIP BOT</span>
          </div>

          <h1>Sewa & Beli Source Code Bot Telegram</h1>

          <p className={styles.heroSubtitle}>
            Solusi otomatisasi grup VIP, monetisasi channel berbayar, dan auto-checkout QRIS/DANA tanpa repot mengurus coding. Siap online 24 jam nonstop.
          </p>

          {/* ── Trust Benefits ── */}
          <div className={styles.trustGrid}>
            <div className={styles.trustItem}>
              <span className={styles.trustIcon}>⚡</span>
              <div>
                <strong>Setup Instan</strong>
                <span>Siap pakai dalam hitungan menit</span>
              </div>
            </div>

            <div className={styles.trustItem}>
              <span className={styles.trustIcon}>💳</span>
              <div>
                <strong>Auto QRIS & DANA</strong>
                <span>Verifikasi pembayaran otomatis</span>
              </div>
            </div>

            <div className={styles.trustItem}>
              <span className={styles.trustIcon}>🛡️</span>
              <div>
                <strong>Server 24/7</strong>
                <span>Uptime stabil & anti delay</span>
              </div>
            </div>

            <div className={styles.trustItem}>
              <span className={styles.trustIcon}>🤝</span>
              <div>
                <strong>Full Bantuan Owner</strong>
                <span>Dipandu sampai bot live</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ── Plans Section ── */}
      <main className={styles.plansSection}>
        <div className={styles.sectionHeader}>
          <p>PILIHAN PAKET</p>
          <h2>Pilih Plan Bot Sesuai Kebutuhan Anda</h2>
          <span>Tersedia sistem sewa bulanan atau beli kepemilikan source code permanen.</span>
        </div>

        <div className={styles.planGrid}>
          {catalog.plans.map((plan) => {
            const isPlanSelected = selected?.plan.code === plan.code;
            const isPro = plan.code === "PRO";

            return (
              <article
                key={plan.code}
                className={`${styles.planCard} ${isPlanSelected ? styles.planCardHighlighted : ""}`}
              >
                {isPro && (
                  <span className={styles.popularBadge}>Paling Populer</span>
                )}

                <div className={styles.planHeader}>
                  <span className={styles.planCode}>{plan.code} PLAN</span>
                  <h3>{plan.name}</h3>
                  <p className={styles.planDescription}>{plan.description}</p>
                </div>

                {/* ── Offer Selector ── */}
                <div className={styles.offerList}>
                  {plan.offers.map((offer) => {
                    const isSelected = selectedOfferSlug === offer.slug;
                    return (
                      <button
                        key={offer.slug}
                        type="button"
                        className={`${styles.offerBtn} ${isSelected ? styles.offerBtnSelected : ""}`}
                        onClick={() => setSelectedOfferSlug(offer.slug)}
                      >
                        <span className={styles.offerTitle}>{offerLabel(offer)}</span>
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
                      <span className={styles.checkIcon}>✓</span>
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
                <strong>Rental</strong>: Anda tinggal pakai, server dan pemeliharaan kami yang kelola penuh.
                <br />
                <strong>Beli Source</strong>: Anda mendapatkan full source code aplikasi untuk di-hosting dan dikembangkan sendiri secara bebas tanpa batas waktu.
              </p>
            </div>

            <div className={styles.faqCard}>
              <h4>Apakah dibantu setup sampai bot online?</h4>
              <p>
                Ya! Setiap pembelian atau sewa bot akan kami pandu langkah demi langkah (konfigurasi token Telegram, webhook, channel VIP, hingga QRIS pembayaran).
              </p>
            </div>

            <div className={styles.faqCard}>
              <h4>Apakah bot mendukung grup private & channel?</h4>
              <p>
                Sangat mendukung. Bot memiliki fitur auto-invite link sekali pakai, auto-approve join request, serta otomatis mengeluarkan (kick) anggota yang masa langganannya habis.
              </p>
            </div>
          </div>
        </section>
      </main>

      {/* ── Sticky Selection / Checkout Bar ── */}
      {selected && (
        <aside className={styles.selectionBar}>
          <div className={styles.selectionInfo}>
            <span>PAKET YANG ANDA PILIH</span>
            <strong>
              {selected.plan.name} Plan · {offerLabel(selected.offer)}
            </strong>
          </div>

          <div className={styles.selectionActions}>
            <a
              href={`https://t.me/masvir?text=${telegramMessage}`}
              target="_blank"
              rel="noopener noreferrer"
              className={styles.orderBtn}
            >
              <span>Hubungi Admin / Pesan Sekarang</span>
              <span>💬</span>
            </a>
          </div>
        </aside>
      )}

      {/* ── Footer ── */}
      <footer className={styles.footer}>
        © {new Date().getFullYear()} VIRALINMAS. Solusi Otomatisasi & Manajemen Bot Telegram Terpercaya.
      </footer>
    </div>
  );
}