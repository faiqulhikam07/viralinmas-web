"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { CustomerAppShell } from "@/components/customer-app-shell";
import {
  getCustomerMe,
  listCustomerOrders,
  listCustomerPayments,
  CustomerMe,
  CustomerOrder,
  CustomerPayment,
  rupiah,
  formatDate,
  statusLabel,
  statusPillClass,
} from "@/lib/customer-portal";

function LoadingPage() {
  return (
    <main className="loadingPage">
      <span className="spinner" /> Memuat pesanan...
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

export default function CustomerOrdersPage() {
  const [user, setUser] = useState<CustomerMe | null>(null);
  const [orders, setOrders] = useState<CustomerOrder[]>([]);
  const [payments, setPayments] = useState<CustomerPayment[]>([]);
  const [loading, setLoading] = useState(true);
  const [authError, setAuthError] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const me = await getCustomerMe();
        if (cancelled) return;
        setUser(me.data);
        const [ordersResponse, paymentsResponse] = await Promise.all([
          listCustomerOrders(),
          listCustomerPayments(),
        ]);
        if (!cancelled) {
          setOrders(ordersResponse.data);
          setPayments(paymentsResponse.data);
        }
      } catch (e) {
        if (!cancelled) {
          const err = e as { status?: number };
          if (err.status === 401) {
            setAuthError(true);
          } else {
            setError(e instanceof Error ? e.message : "Gagal memuat pesanan.");
          }
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    load();
    return () => { cancelled = true; };
  }, []);

  const latestPaymentByOrder = useMemo(() => {
    const result = new Map<string, CustomerPayment>();
    for (const payment of payments) {
      if (!result.has(payment.order_reference)) {
        result.set(payment.order_reference, payment);
      }
    }
    return result;
  }, [payments]);

  if (loading) return <LoadingPage />;
  if (authError) return <AuthRequired />;
  if (!user) return <LoadFailure message={error || "Pesanan tidak dapat dimuat."} />;
  if (error) {
    return (
      <CustomerAppShell user={user}>
        <div className="errorBox" role="alert">{error}</div>
      </CustomerAppShell>
    );
  }

  return (
    <CustomerAppShell user={user}>
      <div className="pageIntro">
        <p className="subtitle">
          Riwayat pesanan Anda. Nominal yang ditampilkan adalah nilai saat pesanan dibuat.
        </p>
      </div>

      <section className="card dashboardSection">
        <div className="panelHeading">
          <div>
            <p className="eyebrow">RIWAYAT PESANAN</p>
            <h2>{orders.length} pesanan</h2>
          </div>
        </div>

        {orders.length === 0 ? (
          <div className="emptyState">Belum ada pesanan.</div>
        ) : (
          <div className="moduleList">
            {orders.map((order) => {
              const payment = latestPaymentByOrder.get(order.order_reference);
              return (
                <div className="moduleRow" key={order.order_reference}>
                  <div>
                    <strong>{order.order_reference}</strong>
                    <span>
                      <span className={`pill ${statusPillClass(order.status)}`}>
                        {statusLabel(order.status)}
                      </span>{" "}
                      {rupiah(order.total_amount)} · {formatDate(order.created_at)}
                    </span>
                    <span>
                      Pembayaran: {payment ? statusLabel(payment.status) : "Belum ada pembayaran"}
                    </span>
                  </div>
                  <Link
                    href={`/app/orders/${encodeURIComponent(order.order_reference)}`}
                    className="secondaryButton smallButton"
                  >
                    Lihat Detail
                  </Link>
                </div>
              );
            })}
          </div>
        )}
      </section>
    </CustomerAppShell>
  );
}
