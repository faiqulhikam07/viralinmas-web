"use client";

import Link from "next/link";
import { use, useCallback, useEffect, useMemo, useState } from "react";

import { CheckoutTelegramLogin } from "@/components/checkout-telegram-login";
import { PublicShell } from "@/components/public-shell";
import { getCustomerMe } from "@/lib/customer-portal";
import { getProductCatalog, PublicProductCatalog } from "@/lib/product-catalog";
import {
  createPublicCheckout,
  createManualCheckout,
  getAvailableManualMethods,
  PublicCheckout,
  PublicCheckoutError,
} from "@/lib/public-checkout";
import styles from "../checkout.module.css";

function rupiah(value: number) {
  return new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency: "IDR",
    maximumFractionDigits: 0,
  }).format(value);
}

export default function CheckoutPage({
  params,
  searchParams,
}: {
  params: Promise<{ productSlug: string }>;
  searchParams: Promise<{ offer?: string }>;
}) {
  const { productSlug } = use(params);
  const { offer: offerSlug = "" } = use(searchParams);
  const [catalog, setCatalog] = useState<PublicProductCatalog | null>(null);
  const [authenticated, setAuthenticated] = useState<boolean | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [checkout, setCheckout] = useState<PublicCheckout | null>(null);
  const [manualMethods, setManualMethods] = useState<Array<"QRIS" | "DANA">>([]);

  const loadIdentity = useCallback(async () => {
    try {
      await getCustomerMe();
      setAuthenticated(true);
    } catch (identityError) {
      const status = (identityError as { status?: number }).status;
      if (status === 401) setAuthenticated(false);
      else setError("Tidak dapat memeriksa sesi customer.");
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    Promise.all([getProductCatalog(productSlug), loadIdentity(), getAvailableManualMethods(productSlug, offerSlug)])
      .then(([data, , methodResponse]) => {
        if (!cancelled) {
          setCatalog(data);
          setManualMethods(methodResponse.data.methods);
        }
      })
      .catch((loadError: unknown) => {
        if (!cancelled) {
          setError(
            loadError instanceof Error
              ? loadError.message
              : "Checkout tidak dapat dimuat.",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [loadIdentity, productSlug, offerSlug]);

  const selected = useMemo(() => {
    if (!catalog) return null;
    for (const plan of catalog.plans) {
      const offer = plan.offers.find((candidate) => candidate.slug === offerSlug);
      if (offer) return { plan, offer };
    }
    return null;
  }, [catalog, offerSlug]);

  async function submitCheckout(method: "QRIS" | "DANA" | "DOKU") {
    if (!selected || selected.offer.price === null) return;
    setSubmitting(true);
    setError("");
    try {
      const storageKey = `viralinmas:checkout-request:${productSlug}:${offerSlug}`;
      let requestId = sessionStorage.getItem(storageKey);
      if (!requestId) {
        requestId = crypto.randomUUID();
        sessionStorage.setItem(storageKey, requestId);
      }
      const input = {
        product_slug: productSlug,
        offer_slug: offerSlug,
        request_id: requestId,
      };
      const response = method === "DOKU"
        ? await createPublicCheckout(input)
        : await createManualCheckout({ ...input, method });
      setCheckout(response.data);
      sessionStorage.setItem(
        "viralinmas:last-checkout-order",
        response.data.order_reference,
      );
      if (response.data.checkout_url) {
        window.location.assign(response.data.checkout_url);
      }
    } catch (submitError) {
      if (submitError instanceof PublicCheckoutError && submitError.status === 401) {
        setAuthenticated(false);
      }
      setError(
        submitError instanceof Error
          ? submitError.message
          : "Checkout gagal dibuat.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <PublicShell>
      <main className={styles.page}>
        <Link className={styles.backLink} href={`/products/${productSlug}`}>
          ← Kembali ke produk
        </Link>
        <h1 className={styles.title}>Checkout</h1>
        <p className={styles.lead}>Periksa pilihan Anda sebelum melanjutkan ke pembayaran aman.</p>

        <div className={styles.card}>
          {loading && <p role="status">Memuat ringkasan checkout…</p>}
          {!loading && (!catalog || !selected) && (
            <p className={styles.error} role="alert">Offer tidak ditemukan atau sudah tidak tersedia.</p>
          )}
          {selected && (
            <>
              <h2>Ringkasan pesanan</h2>
              <div className={styles.summary}>
                <div className={styles.row}><span>Produk</span><strong>{catalog?.name}</strong></div>
                <div className={styles.row}><span>Plan</span><strong>{selected.plan.name}</strong></div>
                <div className={styles.row}><span>Opsi</span><strong>{selected.offer.name}</strong></div>
                <div className={styles.row}><span>Total</span><strong className={styles.price}>{selected.offer.price === null ? "Belum tersedia" : rupiah(selected.offer.price)}</strong></div>
              </div>

              {authenticated === false && (
                <CheckoutTelegramLogin onAuthenticated={() => setAuthenticated(true)} />
              )}
              {authenticated && selected.offer.price !== null && !checkout && (
                <>
                  <p className={styles.notice}>
                    Harga final akan diambil ulang dari server saat pesanan dibuat.
                    Halaman kembali dari provider tidak pernah dianggap sebagai bukti pembayaran.
                  </p>
                  <p className={styles.notice}>Pembayaran manual tersedia hanya untuk offer asli yang diaktifkan OWNER. Katalog demo tidak dapat dibayar.</p>
                  <div className={styles.actions}>
                    {manualMethods.includes("QRIS") && (
                      <button type="button" disabled={submitting} onClick={() => void submitCheckout("QRIS")}>QRIS manual</button>
                    )}
                    {manualMethods.includes("DANA") && (
                      <button type="button" disabled={submitting} onClick={() => void submitCheckout("DANA")}>DANA manual</button>
                    )}
                    {manualMethods.length === 0 && <p role="status" className={styles.notice}>Belum ada metode pembayaran manual yang tersedia untuk offer ini.</p>}
                  </div>
                </>
              )}
              {checkout && (
                <div>
                  <p className={styles.notice}>Pembayaran dibuat. Ikuti instruksi dan periksa statusnya.</p>
                  <div className={styles.actions}>
                    {checkout.checkout_url && <a href={checkout.checkout_url}>Buka pembayaran</a>}
                    <Link className={styles.secondary} href={`/checkout/status/${encodeURIComponent(checkout.order_reference)}`}>Lihat status</Link>
                  </div>
                </div>
              )}
            </>
          )}
          {error && <p className={styles.error} role="alert">{error}</p>}
          <p className={styles.fineprint}>
            Dengan melanjutkan, Anda menyetujui <Link href="/terms">syarat layanan</Link> dan <Link href="/refund-policy">kebijakan refund</Link>.
          </p>
        </div>
      </main>
    </PublicShell>
  );
}
