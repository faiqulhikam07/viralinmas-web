"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { CustomerAppShell } from "@/components/customer-app-shell";
import {
  getCustomerMe,
  listCustomerPayments,
  CustomerMe,
  CustomerPayment,
  rupiah,
  formatDate,
  statusLabel,
  statusPillClass,
} from "@/lib/customer-portal";

function LoadingPage() {
  return (
    <main className="loadingPage">
      <span className="spinner" /> Memuat pembayaran...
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

export default function CustomerPaymentsPage() {
  const [user, setUser] = useState<CustomerMe | null>(null);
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
        const response = await listCustomerPayments();
        if (!cancelled) setPayments(response.data);
      } catch (e) {
        if (!cancelled) {
          const err = e as { status?: number };
          if (err.status === 401) {
            setAuthError(true);
          } else {
            setError(e instanceof Error ? e.message : "Gagal memuat pembayaran.");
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
  if (!user) return <LoadFailure message={error || "Pembayaran tidak dapat dimuat."} />;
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
        <p className="subtitle">Daftar pembayaran Anda</p>
      </div>

      <section className="card dashboardSection">
        <div className="tableToolbar">
          <h2>Pembayaran ({payments.length})</h2>
        </div>
        <div className="dataTableWrap">
          {payments.length === 0 ? (
            <div className="tableEmpty">Belum ada pembayaran.</div>
          ) : (
            <table className="dataTable">
              <thead>
                <tr>
                  <th>Reference</th>
                  <th>Order</th>
                  <th>Provider</th>
                  <th>Amount</th>
                  <th>Status</th>
                  <th>Dibuat</th>
                  <th>Aksi</th>
                </tr>
              </thead>
              <tbody>
                {payments.map((payment) => (
                  <tr key={payment.payment_reference}>
                    <td>
                      <strong>{payment.payment_reference}</strong>
                    </td>
                    <td>{payment.order_reference}</td>
                    <td>{payment.provider_code}</td>
                    <td>{rupiah(payment.amount)}</td>
                    <td>
                      <span className={`pill ${statusPillClass(payment.status)}`}>
                        {statusLabel(payment.status)}
                      </span>
                    </td>
                    <td>{formatDate(payment.created_at)}</td>
                    <td>
                      <Link
                        href={`/app/payments/${encodeURIComponent(payment.payment_reference)}`}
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
