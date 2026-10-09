"use client";

import Link from "next/link";
import { FormEvent, Suspense, useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { AdminContentLoading } from "@/components/admin-content-loading";
import { AppShell } from "@/components/app-shell";
import { Select } from "@/components/select";
import { AuthUser, getMe } from "@/lib/api";
import {
  CommercePayment,
  PaymentStatus,
  listPayments,
  listManualReviews,
  ManualReview,
  rupiah,
} from "@/lib/commerce-payments";

function statusPill(status: PaymentStatus): string {
  if (status === "PAID") return "online";
  if (status === "INITIATED" || status === "PENDING") return "pending";
  return "offline";
}

export default function AdminPaymentsPage() {
  return (
    <Suspense
      fallback={
        <AppShell
          user={null}
          title="Payments"
          subtitle="Riwayat payment commerce dan queue review manual"
        >
          <AdminContentLoading label="Payments" rows={4} />
        </AppShell>
      }
    >
      <AdminPaymentsContent />
    </Suspense>
  );
}

function AdminPaymentsContent() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [payments, setPayments] = useState<CommercePayment[]>([]);
  const [reviews, setReviews] = useState<ManualReview[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [orderFilter, setOrderFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadPayments = useCallback(async (status: string, orderId: string, isOwner = user?.role === "OWNER") => {
    const response = await listPayments({
      status: (status || undefined) as PaymentStatus | undefined,
      order_id: orderId ? Number(orderId) : undefined,
    });
    setPayments(response.data);
    if (isOwner) setReviews((await listManualReviews()).data);
  }, [user?.role]);

  useEffect(() => {
    let cancelled = false;

    async function bootstrap() {
      try {
        const me = await getMe();
        if (cancelled) return;
        setUser(me.data);
        try {
          await loadPayments("", "", me.data.role === "OWNER");
        } catch (e) {
          if (!cancelled) {
            setError(e instanceof Error ? e.message : "Gagal memuat payments.");
          }
        }
      } catch {
        router.replace("/login");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    bootstrap();
    return () => {
      cancelled = true;
    };
  }, [router, loadPayments]);

  async function applyFilter(e: FormEvent) {
    e.preventDefault();
    setError("");
    try {
      await loadPayments(statusFilter, orderFilter);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Gagal memuat payments.");
    }
  }

  if (loading || !user) {
    return (
      <AppShell
        user={user}
        title="Payments"
        subtitle="Riwayat payment commerce dan queue review manual"
      >
        <AdminContentLoading label="Payments" rows={4} />
      </AppShell>
    );
  }

  const paidCount = payments.filter((p) => p.status === "PAID").length;
  const pendingCount = payments.filter(
    (p) => p.status === "INITIATED" || p.status === "PENDING"
  ).length;
  const failedCount = payments.filter(
    (p) =>
      p.status === "FAILED" ||
      p.status === "CANCELLED" ||
      p.status === "EXPIRED"
  ).length;

  return (
    <AppShell
      user={user}
      title="Payments"
      subtitle="Riwayat payment commerce dan queue review manual"
    >
      {error && (
        <div className="errorBox" role="alert">
          {error}
        </div>
      )}

      <section className="pageHeaderRow">
        <div>
          <p className="eyebrow">PAYMENT / PAYMENTS</p>
          <h1>Payments</h1>
          <p className="muted">
            Riwayat payment commerce. OWNER dapat meninjau bukti pembayaran manual;
            status lunas hanya berubah lewat approval yang sah.
          </p>
        </div>
      </section>

      <section className="inlineStats">
        <div className="inlineStat">
          <span>Total</span>
          <strong>{payments.length}</strong>
        </div>
        <div className="inlineStat isSuccess">
          <span>Lunas</span>
          <strong>{paidCount}</strong>
        </div>
        <div className="inlineStat isWarning">
          <span>Menunggu</span>
          <strong>{pendingCount}</strong>
        </div>
        <div className={`inlineStat ${failedCount > 0 ? "isDanger" : undefined}`}>
          <span>Gagal / Batal</span>
          <strong>{failedCount}</strong>
        </div>
      </section>

      {user.role === "OWNER" && (
        <p><Link className="secondaryButton" href="/admin/payments/settings">
          Atur Metode Pembayaran WEB
        </Link></p>
      )}

      {user.role === "OWNER" && (
        <section className="card cardDense">
          <h2>Menunggu review manual ({reviews.length})</h2>
          <div className="moduleList">
            {reviews.length === 0 && <p className="muted">Tidak ada bukti menunggu review.</p>}
            {reviews.map((review) => (
              <div className="moduleRow" key={review.payment_reference}>
                <span>{review.method} · {review.payment_reference}</span>
                <Link className="secondaryButton smallButton" href={`/admin/payments/${encodeURIComponent(review.payment_reference)}`}>Tinjau bukti</Link>
              </div>
            ))}
          </div>
        </section>
      )}

      <section className="card cardTable">
        <div className="tableToolbar">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">PAYMENT LIST</p>
              <h2>Semua Payment</h2>
            </div>
            <span className="panelMeta">{payments.length} item</span>
          </div>

          <form className="toolbarForm" onSubmit={applyFilter}>
            <label className="toolbarField">
              <span>Status</span>
              <Select
                value={statusFilter}
                onChange={setStatusFilter}
                options={[
                  { value: "", label: "Semua status" },
                  { value: "INITIATED", label: "Initiated" },
                  { value: "PENDING", label: "Pending" },
                  { value: "PAID", label: "Lunas" },
                  { value: "FAILED", label: "Gagal" },
                  { value: "CANCELLED", label: "Dibatalkan" },
                  { value: "EXPIRED", label: "Kedaluwarsa" },
                ]}
              />
            </label>
            <label className="toolbarField">
              <span>Order ID</span>
              <input
                type="number"
                min="1"
                value={orderFilter}
                onChange={(e) => setOrderFilter(e.target.value)}
                placeholder="Opsional"
              />
            </label>
            <button type="submit">Terapkan Filter</button>
          </form>
        </div>

        <div className="dataTableWrap">
          <table className="dataTable">
            <thead>
              <tr>
                <th>Reference</th>
                <th>Order</th>
                <th>Provider</th>
                <th data-align="right">Amount</th>
                <th>Status</th>
                <th>Aksi</th>
              </tr>
            </thead>

            <tbody>
              {payments.length === 0 && (
                <tr>
                  <td colSpan={6}>
                    <div className="emptyState">
                      <strong>Belum ada payment.</strong>
                      <span>
                        Payment akan muncul di sini setelah order membuat
                        transaksi pembayaran.
                      </span>
                    </div>
                  </td>
                </tr>
              )}

              {payments.map((payment) => (
                <tr
                  className={payment.status === "PAID" ? "isQuiet" : undefined}
                  key={payment.id}
                >
                  <td>
                    <strong className="mono">
                      {payment.payment_reference}
                    </strong>
                  </td>

                  <td className="mono muted">{payment.order_reference}</td>

                  <td className="muted">{payment.provider_code}</td>

                  <td data-align="right" className="mono">
                    {rupiah(payment.amount)}
                  </td>

                  <td>
                    <span
                      className={`pill tableBadge ${statusPill(payment.status)}`}
                    >
                      {payment.status}
                    </span>
                  </td>

                  <td>
                    <div className="botActions">
                      <Link
                        href={`/admin/payments/${encodeURIComponent(payment.payment_reference)}`}
                        className="secondaryButton smallButton"
                      >
                        Detail
                      </Link>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </AppShell>
  );
}