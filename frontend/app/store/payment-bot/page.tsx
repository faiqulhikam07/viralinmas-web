"use client";

import { useEffect, useMemo, useState } from "react";

import {
  getPaymentBotCatalog,
  PublicProductCatalog,
  PublicProductOffer,
} from "@/lib/product-catalog";

import styles from "./page.module.css";


function offerLabel(
  offer: PublicProductOffer,
): string {
  if (offer.offer_type === "rental") {
    return offer.duration_days
      ? `Rental ${offer.duration_days} Hari`
      : "Rental";
  }

  return "Beli Source";
}


export default function PaymentBotStorePage() {
  const [catalog, setCatalog] =
    useState<PublicProductCatalog | null>(null);

  const [error, setError] =
    useState<string | null>(null);

  const [selectedOfferSlug, setSelectedOfferSlug] =
    useState<string | null>(null);

  useEffect(() => {
    getPaymentBotCatalog()
      .then(setCatalog)
      .catch((err: unknown) => {
        setError(
          err instanceof Error
            ? err.message
            : "Gagal memuat katalog.",
        );
      });
  }, []);

  const selected = useMemo(() => {
    if (!catalog || !selectedOfferSlug) {
      return null;
    }

    for (const plan of catalog.plans) {
      const offer = plan.offers.find(
        (item) => item.slug === selectedOfferSlug,
      );

      if (offer) {
        return {
          plan,
          offer,
        };
      }
    }

    return null;
  }, [catalog, selectedOfferSlug]);

  if (error) {
    return (
      <main className={styles.statePage}>
        <strong>Catalog tidak dapat dimuat.</strong>
        <span>{error}</span>
      </main>
    );
  }

  if (!catalog) {
    return (
      <main className={styles.statePage}>
        Memuat katalog Payment Bot...
      </main>
    );
  }

  return (
    <main className={styles.page}>
      <header className={styles.header}>
        <div className={styles.navbar}>
          <strong>VIRALINMAS</strong>

          <a href="/login">
            Admin Login
          </a>
        </div>

        <div className={styles.hero}>
          <p className={styles.eyebrow}>
            TELEGRAM BUSINESS AUTOMATION
          </p>

          <h1>{catalog.name}</h1>

          <p>
            {catalog.description}
          </p>

          <span>
            Pilih plan dan tipe pembelian sesuai
            kebutuhan bisnis Anda.
          </span>
        </div>
      </header>

      <section className={styles.plansSection}>
        <div className={styles.sectionHeading}>
          <p>PAKET</p>
          <h2>Pilih Plan Payment Bot</h2>
        </div>

        <div className={styles.planGrid}>
          {catalog.plans.map((plan) => {
            const isPlanSelected =
              selected?.plan.code === plan.code;

            return (
              <article
                key={plan.code}
                className={`${styles.planCard} ${
                  isPlanSelected
                    ? styles.planCardSelected
                    : ""
                }`}
              >
                <div>
                  <span className={styles.planCode}>
                    {plan.code}
                  </span>

                  <h3>{plan.name}</h3>

                  <p className={styles.description}>
                    {plan.description}
                  </p>
                </div>

                <div className={styles.offerList}>
                  {plan.offers.map((offer) => {
                    const isSelected =
                      selectedOfferSlug === offer.slug;

                    return (
                      <button
                        key={offer.slug}
                        type="button"
                        className={`${styles.offer} ${
                          isSelected
                            ? styles.offerSelected
                            : ""
                        }`}
                        onClick={() =>
                          setSelectedOfferSlug(
                            offer.slug,
                          )
                        }
                      >
                        <span>
                          {offerLabel(offer)}
                        </span>

                        <small>
                          {isSelected
                            ? "Dipilih"
                            : "Pilih paket"}
                        </small>
                      </button>
                    );
                  })}
                </div>

                <div className={styles.capabilityHeader}>
                  <strong>
                    {plan.capabilities.length} fitur
                  </strong>
                </div>

                <div className={styles.capabilityList}>
                  {plan.capabilities.map(
                    (capability) => (
                      <div
                        key={capability.key}
                        className={styles.capability}
                      >
                        <span>✓</span>

                        <div>
                          <strong>
                            {capability.name}
                          </strong>

                          <small>
                            {capability.category}
                          </small>
                        </div>
                      </div>
                    ),
                  )}
                </div>
              </article>
            );
          })}
        </div>
      </section>

      {selected && (
        <section className={styles.selectionBar}>
          <div>
            <span>PILIHAN ANDA</span>

            <strong>
              {selected.plan.name} ·{" "}
              {offerLabel(selected.offer)}
            </strong>
          </div>

          <div className={styles.selectionAction}>
            <span>
              Harga belum ditentukan
            </span>

            <button
              type="button"
              disabled
            >
              Checkout segera tersedia
            </button>
          </div>
        </section>
      )}

      <footer className={styles.footer}>
        VIRALINMAS · Payment Bot Platform
      </footer>
    </main>
  );
}