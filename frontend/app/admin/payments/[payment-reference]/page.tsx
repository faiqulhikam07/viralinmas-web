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

function statusPill(status: CommercePayment["status"]): string {
  if (status === "PAID") return "online";
  if (status === "INITIATED" || status === "PENDING") return "pending";
  return "offline";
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
          {error}
        </div>
      )}

      {payment && (
        <>
          <section className="pageHeaderRow">
            <div>
              <p className="eyebrow">PAYMENT / DETAIL</p>
              <h1 className="mono">{payment.payment_reference}</h1>
              <p className="muted">
                {payment.status} · {rupiah(payment.amount)}
              </p>
            </div>
          </section>

          <section className="inlineStats">
            <div className="inlineStat">
              <span>Status</span>
              <strong>{payment.status}</strong>
            </div>
            <div className="inlineStat isSuccess">
              <span>Nominal ({payment.currency})</span>
              <strong>{rupiah(payment.amount)}</strong>
            </div>
            <div className="inlineStat">
              <span>Provider</span>
              <strong>{payment.provider_code}</strong>
            </div>
            <div className="inlineStat">
              <span>Kedaluwarsa</span>
              <strong>{dateTime(payment.expires_at)}</strong>
            </div>
          </section>

          <section className="opsSplit">
            <section className="card cardDense">
              <div className="panelHeading">
                <div>
                  <p className="eyebrow">PAYMENT</p>
                  <h2>Detail Payment</h2>
                </div>
                <span
                  className={`pill tableBadge ${statusPill(payment.status)}`}
                >
                  {payment.status}
                </span>
              </div>

              <div className="moduleList">
                <div className="moduleRow">
                  <span>Reference</span>
                  <strong className="mono">
                    {payment.payment_reference}
                  </strong>
                </div>
                <div className="moduleRow">
                  <span>Status</span>
                  <span
                    className={`pill tableBadge ${statusPill(payment.status)}`}
                  >
                    {payment.status}
                  </span>
                </div>
                <div className="moduleRow">
                  <span>Nominal ({payment.currency})</span>
                  <strong className="mono">{rupiah(payment.amount)}</strong>
                </div>
                <div className="moduleRow">
                  <span>Provider</span>
                  <strong className="mono">
                    {payment.provider_code}
                    {payment.provider_payment_id
                      ? ` · ${payment.provider_payment_id}`
                      : ""}
                  </strong>
                </div>
                <div className="moduleRow">
                  <span>Kedaluwarsa</span>
                  <strong>{dateTime(payment.expires_at)}</strong>
                </div>
              </div>
            </section>

            <section className="card cardDense">
              <div className="panelHeading">
                <div>
                  <p className="eyebrow">RELASI</p>
                  <h2>Order &amp; Metadata</h2>
                </div>
              </div>

              <div className="moduleList">
                <div className="moduleRow">
                  <span>Order</span>
                  <Link
                    href={`/admin/orders/${payment.order_id}`}
                    className="secondaryButton smallButton mono"
                  >
                    {payment.order_reference}
                  </Link>
                </div>
                <div className="moduleRow">
                  <span>Order ID</span>
                  <strong className="mono">{payment.order_id}</strong>
                </div>
                <div className="moduleRow">
                  <span>Dibuat</span>
                  <strong className="muted">
                    {dateTime(payment.created_at)}
                  </strong>
                </div>
                <div className="moduleRow">
                  <span>Diperbarui</span>
                  <strong className="muted">
                    {dateTime(payment.updated_at)}
                  </strong>
                </div>
              </div>
            </section>
          </section>

          <div className="botActions">
            <Link href="/admin/payments" className="secondaryButton">
              Kembali ke Payments
            </Link>
          </div>
        </>
      )}
    </AppShell>
  );
}
