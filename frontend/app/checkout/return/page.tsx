"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { PublicShell } from "@/components/public-shell";
import styles from "../checkout.module.css";

export default function CheckoutReturnPage() {
  const router = useRouter();
  const [missing, setMissing] = useState(false);

  useEffect(() => {
    const searchParams = new URLSearchParams(window.location.search);
    const reference =
      searchParams.get("order_reference") ??
      sessionStorage.getItem("viralinmas:last-checkout-order");
    if (reference) {
      router.replace(`/checkout/status/${encodeURIComponent(reference)}`);
    } else {
      setMissing(true);
    }
  }, [router]);

  return (
    <PublicShell>
      <main className={styles.page}>
        <div className={styles.card}>
          {!missing ? (
            <p role="status">Mengambil status pembayaran dari VIRALINMAS…</p>
          ) : (
            <>
              <h1>Referensi checkout tidak ditemukan</h1>
              <p>Redirect provider bukan bukti pembayaran. Buka kembali checkout dari produk yang Anda pilih.</p>
              <Link href="/products">Lihat produk</Link>
            </>
          )}
        </div>
      </main>
    </PublicShell>
  );
}
