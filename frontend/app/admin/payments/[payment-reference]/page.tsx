"use client";

import Link from "next/link";
import { use, useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { AdminContentLoading } from "@/components/admin-content-loading";
import { AppShell } from "@/components/app-shell";
import { AuthUser, getMe } from "@/lib/api";
import {
  CommercePayment,
  getPayment,
  rupiah,
} from "@/lib/commerce-payments";

function dateTime(value: string | null) {
  if (!value) return "-";
  return new Date(value).toLocaleString("id-ID");
}

export default function AdminPaymentDetailPage({
  params,
}: {
  params: Promise<{ "payment-reference": string }>;
}) {
  const { "payment-reference": reference } = use(params);
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [payment, setPayment] = useState<CommercePayment | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadPayment = useCallback(async () => {
    const response = await getPayment(reference);
    setPayment(response.data);
  }, [reference]);

  useEffect(() => {
    let cancelled = false;

    async function bootstrap() {
      try {
        const me = await getMe();
        if (cancelled) return;
        setUser(me.data);
        try {
          await loadPayment();
        } catch (e) {
          if (!cancelled) {
            setError(e instanceof Error ? e.message : "Gagal memuat payment.");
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
  }, [router, loadPayment]);

  if (loading || !user) {
    return (
      <AppShell
        user={user}
        title="Payment Detail"
        subtitle="Detail payment commerce (read-only)"
      >
        <AdminContentLoading label="Payment Detail" rows={4} />
      </AppShell>
    );
  }

  return (
    <AppShell
      user={user}
      title="Payment Detail"
      subtitle="Detail payment commerce (read-only)"
    >
      {error && (
        <div className="errorBox" role="alert">
          {error}{" "}
          <Link href="/admin/payments" className="secondaryButton smallButton">
            Kembali
          </Link>
        </div>
      )}

      {payment && (
        <>
          <section className="card dashboardSection">
            <p className="eyebrow">PAYMENT {payment.payment_reference}</p>
            <h2>
              {payment.status} · {rupiah(payment.amount)}
            </h2>
            <div className="moduleList">
              <div className="moduleRow">
                <span>Reference</span>
                <strong>{payment.payment_reference}</strong>
              </div>
              <div className="moduleRow">
                <span>Order</span>
                <strong>
                  <Link href={`/admin/orders/${payment.order_id}`}>
                    {payment.order_reference}
                  </Link>
                </strong>
              </div>
              <div className="moduleRow">
                <span>Status</span>
                <strong>{payment.status}</strong>
              </div>
              <div className="moduleRow">
                <span>Provider</span>
                <strong>
                  {payment.provider_code}
                  {payment.provider_payment_id
                    ? ` · ${payment.provider_payment_id}`
                    : ""}
                </strong>
              </div>
              <div className="moduleRow">
                <span>Nominal ({payment.currency})</span>
                <strong>{rupiah(payment.amount)}</strong>
              </div>
              <div className="moduleRow">
                <span>Kedaluwarsa</span>
                <strong>{dateTime(payment.expires_at)}</strong>
              </div>
              <div className="moduleRow">
                <span>Dibuat</span>
                <strong>{dateTime(payment.created_at)}</strong>
              </div>
              <div className="moduleRow">
                <span>Diperbarui</span>
                <strong>{dateTime(payment.updated_at)}</strong>
              </div>
            </div>
          </section>

          <Link href="/admin/payments" className="secondaryButton">
            Kembali ke Payments
          </Link>
        </>
      )}
    </AppShell>
  );
}
