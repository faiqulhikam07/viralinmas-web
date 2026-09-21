"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { CustomerAppShell } from "@/components/customer-app-shell";
import {
  getCustomerMe,
  listCustomerOrders,
  CustomerMe,
  CustomerOrder,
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
        const response = await listCustomerOrders();
        if (!cancelled) setOrders(response.data);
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
        <p className="subtitle">Daftar pesanan Anda</p>
      </div>

      <section className="card dashboardSection">
        <div className="tableToolbar">
          <h2>Pesanan ({orders.length})</h2>
        </div>
        <div className="dataTableWrap">
          {orders.length === 0 ? (
            <div className="tableEmpty">Belum ada pesanan.</div>
          ) : (
            <table className="dataTable">
              <thead>
                <tr>
                  <th>Reference</th>
                  <th>Status</th>
                  <th>Total</th>
                  <th>Dibuat</th>
                  <th>Aksi</th>
                </tr>
              </thead>
              <tbody>
                {orders.map((order) => (
                  <tr key={order.order_reference}>
                    <td>
                      <strong>{order.order_reference}</strong>
                    </td>
                    <td>
                      <span className={`pill ${statusPillClass(order.status)}`}>
                        {statusLabel(order.status)}
                      </span>
                    </td>
                    <td>{rupiah(order.total_amount)}</td>
                    <td>{formatDate(order.created_at)}</td>
                    <td>
                      <Link
                        href={`/app/orders/${encodeURIComponent(order.order_reference)}`}
                        className="secondaryButton smallButton"
                      >
                        Detail
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </section>
    </CustomerAppShell>
  );
}
