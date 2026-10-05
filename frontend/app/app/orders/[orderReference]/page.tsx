"use client";

import Link from "next/link";
import { use, useEffect, useState } from "react";

import { CustomerAppShell } from "@/components/customer-app-shell";
import {
  getCustomerMe,
  getCustomerOrder,
  listCustomerPayments,
  CustomerMe,
  CustomerOrder,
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
      <span className="spinner" /> Memuat detail pesanan...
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

export default function CustomerOrderDetailPage({
  params,
}: {
  params: Promise<{ orderReference: string }>;
}) {
  const { orderReference } = use(params);
  const [user, setUser] = useState<CustomerMe | null>(null);
  const [order, setOrder] = useState<CustomerOrder | null>(null);
  const [payments, setPayments] = useState<CustomerPayment[]>([]);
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
        const [orderResponse, paymentsResponse] = await Promise.all([
          getCustomerOrder(orderReference),
          listCustomerPayments({ order_reference: orderReference }),
        ]);
        if (!cancelled) {
          setOrder(orderResponse.data);
          setPayments(paymentsResponse.data);
        }
      } catch (e) {
        if (!cancelled) {
          const err = e as { status?: number };
          if (err.status === 401) {
            setAuthError(true);
          } else if (err.status === 404) {
            setNotFound(true);
          } else {
            setError(e instanceof Error ? e.message : "Gagal memuat detail pesanan.");
          }
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    load();
    return () => { cancelled = true; };
  }, [orderReference]);

  if (loading) return <LoadingPage />;
  if (authError) return <AuthRequired />;
  if (!user) return <LoadFailure message={error || "Pesanan tidak dapat dimuat."} />;
  if (notFound) {
    return (
      <CustomerAppShell user={user}>
        <div className="errorBox" role="alert">Pesanan tidak ditemukan.</div>
        <Link href="/app/orders" className="secondaryButton">
          Kembali ke Daftar Pesanan
        </Link>
      </CustomerAppShell>
    );
  }
  if (error || !order) {
    return (
      <CustomerAppShell user={user}>
        <div className="errorBox" role="alert">
          {error || "Pesanan tidak dapat dimuat."}
        </div>
      </CustomerAppShell>
    );
  }

  return (
    <CustomerAppShell user={user}>
      <section className="card dashboardSection">
        <div className="panelHeading">
          <div>
            <p className="eyebrow">PESANAN {order.order_reference}</p>
            <h2>
              {statusLabel(order.status)} · {rupiah(order.total_amount)}
            </h2>
          </div>
        </div>
        <div className="moduleList">
          <div className="moduleRow">
            <span>Nomor Pesanan</span>
            <strong>{order.order_reference}</strong>
          </div>
          <div className="moduleRow">
            <span>Status</span>
            <strong>
              <span className={`pill ${statusPillClass(order.status)}`}>
                {statusLabel(order.status)}
              </span>
            </strong>
          </div>
          <div className="moduleRow">
            <span>Subtotal / Total</span>
            <strong>
              {rupiah(order.subtotal_amount)} / {rupiah(order.total_amount)}
            </strong>
          </div>
          <div className="moduleRow">
            <span>Dibuat</span>
            <strong>{formatDate(order.created_at)}</strong>
          </div>
          <div className="moduleRow">
            <span>Dikirim untuk Pembayaran</span>
            <strong>{formatDate(order.submitted_at)}</strong>
          </div>
          {order.cancelled_at && (
            <div className="moduleRow">
              <span>Dibatalkan</span>
              <strong>{formatDate(order.cancelled_at)}</strong>
            </div>
          )}
        </div>
      </section>

      <section className="card dashboardSection">
        <p className="eyebrow">RINCIAN PESANAN</p>
        <h2>Produk ({order.items.length})</h2>
        {order.items.length === 0 ? (
          <div className="emptyState">Rincian produk belum tersedia.</div>
        ) : (
          <div className="moduleList">
            {order.items.map((item, index) => (
              <div className="moduleRow" key={`${item.product_slug}-${item.plan_slug}-${item.offer_slug}-${index}`}>
                <div>
                  <strong>{item.product_name}</strong>
                  <span>
                    Paket {item.plan_name} · {item.offer_name}
                    {item.duration_days ? ` · ${item.duration_days} hari` : ""}
                  </span>
                  <span>
                    {item.quantity} × {rupiah(item.unit_amount)}
                  </span>
                </div>
                <strong>{rupiah(item.line_total)}</strong>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="card dashboardSection">
        <div className="panelHeading">
          <div>
            <p className="eyebrow">PEMBAYARAN</p>
            <h2>Riwayat Pembayaran</h2>
          </div>
        </div>
        {payments.length === 0 ? (
          <div className="emptyState">Belum ada pembayaran untuk pesanan ini.</div>
        ) : (
          <div className="moduleList">
            {payments.map((payment) => (
              <div className="moduleRow" key={payment.payment_reference}>
                <div>
                  <strong>{payment.payment_reference}</strong>
                  <span>
                    {providerLabel(payment.provider_code)} · {rupiah(payment.amount)}
                  </span>
                  <span>
                    <span className={`pill ${statusPillClass(payment.status)}`}>
                      {statusLabel(payment.status)}
                    </span>{" "}
                    {formatDate(payment.created_at)}
                  </span>
                </div>
                <Link
                  href={`/app/payments/${encodeURIComponent(payment.payment_reference)}`}
                  className="secondaryButton smallButton"
                >
                  Lihat Pembayaran
                </Link>
              </div>
            ))}
          </div>
        )}
      </section>

      <Link href="/app/orders" className="secondaryButton">
        Kembali ke Pesanan
      </Link>
    </CustomerAppShell>
  );
}
