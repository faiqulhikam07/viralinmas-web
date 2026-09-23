"use client";

import Link from "next/link";
import { use, useCallback, useEffect, useState } from "react";

import { CheckoutTelegramLogin } from "@/components/checkout-telegram-login";
import { PublicShell } from "@/components/public-shell";
import {
  getPublicCheckout,
  PublicCheckout,
  PublicCheckoutError,
} from "@/lib/public-checkout";
import styles from "../../checkout.module.css";

function rupiah(value: number) {
  return new Intl.NumberFormat("id-ID", { style: "currency", currency: "IDR", maximumFractionDigits: 0 }).format(value);
}

export default function CheckoutStatusPage({ params }: { params: Promise<{ orderReference: string }> }) {
  const { orderReference } = use(params);
  const [checkout, setCheckout] = useState<PublicCheckout | null>(null);
  const [loading, setLoading] = useState(true);
  const [needsLogin, setNeedsLogin] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const response = await getPublicCheckout(orderReference);
      setCheckout(response.data);
      setNeedsLogin(false);
      setError("");
    } catch (loadError) {
      if (loadError instanceof PublicCheckoutError && loadError.status === 401) {
        setNeedsLogin(true);
      } else {
        setError(loadError instanceof Error ? loadError.message : "Status tidak dapat dimuat.");
      }
    } finally {
      setLoading(false);
    }
  }, [orderReference]);

  useEffect(() => { void load(); }, [load]);

  useEffect(() => {
    if (!checkout || !["INITIATED", "PENDING"].includes(checkout.payment_status)) return;
    const timer = setTimeout(() => void load(), 3000);
    return () => clearTimeout(timer);
  }, [checkout, load]);

  const paid = checkout?.payment_status === "PAID" && checkout.order_status === "PAID";
  const terminalFailure = checkout && ["FAILED", "CANCELLED", "EXPIRED"].includes(checkout.payment_status);

  return (
    <PublicShell>
      <main className={styles.page}>
        <Link className={styles.backLink} href="/products">← Kembali ke produk</Link>
        <h1 className={styles.title}>Status pembayaran</h1>
        <p className={styles.lead}>Status ini berasal dari backend VIRALINMAS, bukan dari redirect browser.</p>
        <div className={styles.card}>
          {loading && <p role="status">Memeriksa status pembayaran…</p>}
          {needsLogin && <CheckoutTelegramLogin onAuthenticated={() => void load()} />}
          {checkout && (
            <>
              <span className={styles.status}>{checkout.payment_status}</span>
              {paid ? (
                <p className={styles.success} role="status">Pembayaran terverifikasi dan pesanan sudah berstatus PAID.</p>
              ) : terminalFailure ? (
                <p className={styles.error} role="status">Pembayaran {checkout.payment_status.toLowerCase()}. Tidak ada status sukses yang dibuat oleh halaman ini.</p>
              ) : (
                <p className={styles.notice} role="status">Pembayaran masih menunggu verifikasi provider. Halaman ini akan memeriksa ulang secara otomatis.</p>
              )}
              <div className={styles.summary}>
                <div className={styles.row}><span>Pesanan</span><strong>{checkout.order_reference}</strong></div>
                <div className={styles.row}><span>Produk</span><strong>{checkout.item.product_name}</strong></div>
                <div className={styles.row}><span>Paket</span><strong>{checkout.item.plan_name} · {checkout.item.offer_name}</strong></div>
                <div className={styles.row}><span>Total</span><strong className={styles.price}>{rupiah(checkout.total_amount)}</strong></div>
              </div>
              <div className={styles.actions}>
                {!paid && checkout.checkout_url && <a className={styles.primary} href={checkout.checkout_url}>Lanjutkan pembayaran</a>}
                <button className={styles.secondary} type="button" onClick={() => void load()}>Periksa lagi</button>
              </div>
            </>
          )}
          {error && <p className={styles.error} role="alert">{error}</p>}
        </div>
      </main>
    </PublicShell>
  );
}

