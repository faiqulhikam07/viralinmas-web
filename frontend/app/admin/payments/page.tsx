"use client";

import Link from "next/link";
import { FormEvent, Suspense, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { AdminContentLoading } from "@/components/admin-content-loading";
import { AppShell } from "@/components/app-shell";
import { Select } from "@/components/select";
import { AuthUser, getMe } from "@/lib/api";
import {
  CommercePayment,
  PaymentStatus,
  listPayments,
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
          subtitle="Riwayat payment commerce (read-only, tanpa mark paid manual)"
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
  const [statusFilter, setStatusFilter] = useState("");
  const [orderFilter, setOrderFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadPayments(status: string, orderId: string) {
    const response = await listPayments({
      status: (status || undefined) as PaymentStatus | undefined,
      order_id: orderId ? Number(orderId) : undefined,
    });
    setPayments(response.data);
  }

  useEffect(() => {
    let cancelled = false;

    async function bootstrap() {
      try {
        const me = await getMe();
        if (cancelled) return;
        setUser(me.data);
        try {
          await loadPayments("", "");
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
  }, [router]);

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
        subtitle="Riwayat payment commerce (read-only, tanpa mark paid manual)"
      >
        <AdminContentLoading label="Payments" rows={4} />
      </AppShell>
    );
  }

  return (
    <AppShell
      user={user}
      title="Payments"
      subtitle="Riwayat payment commerce (read-only, tanpa mark paid manual)"
    >
      {error && (
        <div className="errorBox" role="alert">
          {error}
        </div>
      )}

      <section className="card dashboardSection">
        <p className="eyebrow">FILTER</p>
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
      </section>

      <section className="card dashboardSection">
        <p className="eyebrow">PAYMENT LIST</p>
        <h2>Semua Payment ({payments.length})</h2>
        <div className="moduleList">
          {payments.length === 0 && (
            <div className="moduleRow">
              <span className="muted">Belum ada payment.</span>
            </div>
          )}
          {payments.map((payment) => (
            <div className="moduleRow" key={payment.id}>
              <div>
                <strong>{payment.payment_reference}</strong>
                <span>
                  Order {payment.order_reference} · {payment.provider_code} ·{" "}
                  {rupiah(payment.amount)}
                </span>
              </div>
              <div className="botActions">
                <span className={`pill ${statusPill(payment.status)}`}>
                  {payment.status}
                </span>
                <Link
                  href={`/admin/payments/${encodeURIComponent(payment.payment_reference)}`}
                  className="secondaryButton smallButton"
                >
                  Detail
                </Link>
              </div>
            </div>
          ))}
        </div>
      </section>
    </AppShell>
  );
}
