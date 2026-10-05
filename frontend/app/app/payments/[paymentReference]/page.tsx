"use client";

import Link from "next/link";
import { use, useEffect, useState } from "react";

import { CustomerAppShell } from "@/components/customer-app-shell";
import {
  getCustomerMe,
  getCustomerPayment,
  CustomerMe,
  CustomerPayment,
  providerLabel,
  rupiah,
  formatDate,
  statusLabel,
  statusPillClass,
} from "@/lib/customer-portal";

function LoadingPage() {
  return (
    <main className="loadingPage">
      <span className="spinner" /> Memuat detail pembayaran...
    </main>
  );
}

function AuthRequired() {
  return (
    <main className="loadingPage" style={{ flexDirection: "column", gap: "1rem", textAlign: "center" }}>
      <div className="errorBox" role="alert">
        Anda perlu masuk melalui Telegram untuk membuka portal.
      </div>
      <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap" }}>
        <Link href="/" className="secondaryButton">
          Kembali ke Beranda
        </Link>
        <Link href="/products" className="secondaryButton">
          Lihat Produk
        </Link>
      </div>
    </main>
  );
}

function LoadFailure({ message }: { message: string }) {
  return (
    <main className="loadingPage" style={{ flexDirection: "column", gap: "1rem", textAlign: "center" }}>
      <div className="errorBox" role="alert">{message}</div>
      <Link href="/" className="secondaryButton">
        Kembali ke Beranda
      </Link>
    </main>
  );
}

export default function CustomerPaymentDetailPage({
  params,
}: {
  params: Promise<{ paymentReference: string }>;
}) {
  const { paymentReference } = use(params);
  const [user, setUser] = useState<CustomerMe | null>(null);
  const [payment, setPayment] = useState<CustomerPayment | null>(null);
  const [loading, setLoading] = useState(true);
  const [authError, setAuthError] = useState(false);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const me = await getCustomerMe();
        if (cancelled) return;
        setUser(me.data);
        const response = await getCustomerPayment(paymentReference);
        if (!cancelled) setPayment(response.data);
      } catch (e) {
        if (!cancelled) {
          const err = e as { status?: number };
          if (err.status === 401) {
            setAuthError(true);
          } else if (err.status === 404) {
            setNotFound(true);
          } else {
            setError(e instanceof Error ? e.message : "Gagal memuat detail pembayaran.");
          }
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    load();
    return () => { cancelled = true; };
  }, [paymentReference]);

  if (loading) return <LoadingPage />;
  if (authError) return <AuthRequired />;
  if (!user) return <LoadFailure message={error || "Pembayaran tidak dapat dimuat."} />;
  if (notFound) {
    return (
      <CustomerAppShell user={user}>
        <div className="errorBox" role="alert">Pembayaran tidak ditemukan.</div>
        <Link href="/app/payments" className="secondaryButton">
          Kembali ke Daftar Pembayaran
        </Link>
      </CustomerAppShell>
    );
  }
  if (error || !payment) {
    return (
      <CustomerAppShell user={user}>
        <div className="errorBox" role="alert">
          {error || "Pembayaran tidak dapat dimuat."}
        </div>
      </CustomerAppShell>
    );
  }

  return (
    <CustomerAppShell user={user}>
      <section className="card dashboardSection">
        <div className="panelHeading">
          <div>
            <p className="eyebrow">PEMBAYARAN {payment.payment_reference}</p>
            <h2>
              {statusLabel(payment.status)} · {rupiah(payment.amount)}
            </h2>
          </div>
        </div>
        <div className="moduleList">
          <div className="moduleRow">
            <span>Nomor Pembayaran</span>
            <strong>{payment.payment_reference}</strong>
          </div>
          <div className="moduleRow">
            <span>Pesanan</span>
            <strong>
              <Link
                href={`/app/orders/${encodeURIComponent(payment.order_reference)}`}
                className="panelLink"
              >
                {payment.order_reference}
              </Link>
            </strong>
          </div>
          <div className="moduleRow">
            <span>Penyedia Pembayaran</span>
            <strong>{providerLabel(payment.provider_code)}</strong>
          </div>
          <div className="moduleRow">
            <span>Nominal</span>
            <strong>{rupiah(payment.amount)}</strong>
          </div>
          <div className="moduleRow">
            <span>Status</span>
            <strong>
              <span className={`pill ${statusPillClass(payment.status)}`}>
                {statusLabel(payment.status)}
              </span>
            </strong>
          </div>
          <div className="moduleRow">
            <span>Dibuat</span>
            <strong>{formatDate(payment.created_at)}</strong>
          </div>
          {payment.expires_at && (
            <div className="moduleRow">
              <span>Kedaluwarsa</span>
              <strong>{formatDate(payment.expires_at)}</strong>
            </div>
          )}
          {payment.paid_at && (
            <div className="moduleRow">
              <span>Dibayar</span>
              <strong>{formatDate(payment.paid_at)}</strong>
            </div>
          )}
          {payment.cancelled_at && (
            <div className="moduleRow">
              <span>Dibatalkan</span>
              <strong>{formatDate(payment.cancelled_at)}</strong>
            </div>
          )}
          <div className="moduleRow">
            <span>Diperbarui</span>
            <strong>{formatDate(payment.updated_at)}</strong>
          </div>
        </div>
      </section>

      <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap" }}>
        <Link href="/app/payments" className="secondaryButton">
          Kembali ke Pembayaran
        </Link>
        <Link
          href={`/app/orders/${encodeURIComponent(payment.order_reference)}`}
          className="secondaryButton"
        >
          Lihat Pesanan
        </Link>
      </div>
    </CustomerAppShell>
  );
}
