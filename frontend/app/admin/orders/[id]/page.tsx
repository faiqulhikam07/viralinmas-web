"use client";

import Link from "next/link";
import { use, useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { AdminContentLoading } from "@/components/admin-content-loading";
import { AppShell } from "@/components/app-shell";
import { AuthUser, getMe } from "@/lib/api";
import {
  CommerceOrder,
  cancelOrder,
  getOrder,
  rupiah,
  submitOrder,
} from "@/lib/commerce-orders";
import {
  CommercePayment,
  listPayments,
} from "@/lib/commerce-payments";

function dateTime(value: string | null) {
  if (!value) return "-";
  return new Date(value).toLocaleString("id-ID");
}

export default function AdminOrderDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [order, setOrder] = useState<CommerceOrder | null>(null);
  const [payments, setPayments] = useState<CommercePayment[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const isOwner = user?.role === "OWNER";

  const loadOrder = useCallback(async () => {
    const orderId = Number(id);
    const [orderResponse, paymentResponse] = await Promise.all([
      getOrder(orderId),
      listPayments({ order_id: orderId }),
    ]);
    setOrder(orderResponse.data);
    setPayments(paymentResponse.data);
  }, [id]);

  useEffect(() => {
    let cancelled = false;

    async function bootstrap() {
      try {
        const me = await getMe();
        if (cancelled) return;
        setUser(me.data);
        try {
          await loadOrder();
        } catch (e) {
          if (!cancelled) {
            setError(e instanceof Error ? e.message : "Gagal memuat order.");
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
  }, [router, loadOrder]);

  async function runTransition(
    action: (orderId: number) => Promise<{ data: CommerceOrder }>,
    okMessage: string,
  ) {
    if (!order) return;
    setError("");
    setSuccess("");
    setBusy(true);
    try {
      const response = await action(order.id);
      setOrder(response.data);
      setSuccess(okMessage);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Transisi status gagal.");
    } finally {
      setBusy(false);
    }
  }

  if (loading || !user) {
    return (
      <AppShell user={user} title="Order Detail" subtitle="Snapshot quote commerce">
        <AdminContentLoading label="Order Detail" rows={4} />
      </AppShell>
    );
  }

  return (
    <AppShell user={user} title="Order Detail" subtitle="Snapshot quote commerce">
      {error && (
        <div className="errorBox" role="alert">
          {error}{" "}
          <Link href="/admin/orders" className="secondaryButton smallButton">
            Kembali
          </Link>
        </div>
      )}
      {success && <div className="successBox">{success}</div>}

      {order && (
        <>
          <section className="card dashboardSection">
            <p className="eyebrow">ORDER {order.order_reference}</p>
            <h2>
              {order.status} · {rupiah(order.total_amount)}
            </h2>
            <div className="moduleList">
              <div className="moduleRow">
                <span>Reference</span>
                <strong>{order.order_reference}</strong>
              </div>
              <div className="moduleRow">
                <span>Customer</span>
                <strong>
                  <Link
                    href={`/admin/customers/${order.customer.id}`}
                  >
                    #{order.customer.id} ·{" "}
                    {order.customer.telegram_username
                      ? `@${order.customer.telegram_username}`
                      : `Telegram ${order.customer.telegram_user_id}`}
                  </Link>
                </strong>
              </div>
              <div className="moduleRow">
                <span>Status</span>
                <strong>{order.status}</strong>
              </div>
              <div className="moduleRow">
                <span>Subtotal / Total ({order.currency})</span>
                <strong>
                  {rupiah(order.subtotal_amount)} / {rupiah(order.total_amount)}
                </strong>
              </div>
              <div className="moduleRow">
                <span>Dibuat</span>
                <strong>{dateTime(order.created_at)}</strong>
              </div>
              <div className="moduleRow">
                <span>Disubmit</span>
                <strong>{dateTime(order.submitted_at)}</strong>
              </div>
              <div className="moduleRow">
                <span>Dibatalkan</span>
                <strong>{dateTime(order.cancelled_at)}</strong>
              </div>
            </div>

            {isOwner && order.status === "DRAFT" && (
              <div className="botActions" style={{ marginTop: "12px" }}>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => runTransition(submitOrder, "Order disubmit ke AWAITING_PAYMENT.")}
                >
                  Submit ke Pembayaran
                </button>
                <button
                  type="button"
                  className="secondaryButton"
                  disabled={busy}
                  onClick={() => runTransition(cancelOrder, "Order dibatalkan.")}
                >
                  Batalkan Order
                </button>
              </div>
            )}
            {isOwner && order.status === "AWAITING_PAYMENT" && (
              <div className="botActions" style={{ marginTop: "12px" }}>
                <button
                  type="button"
                  className="secondaryButton"
                  disabled={busy}
                  onClick={() => runTransition(cancelOrder, "Order dibatalkan.")}
                >
                  Batalkan Order
                </button>
              </div>
            )}
          </section>

          <section className="card dashboardSection">
            <p className="eyebrow">ITEM SNAPSHOT (IMMUTABLE)</p>
            <h2>Items ({order.items.length})</h2>
            <div className="moduleList">
              {order.items.map((item) => (
                <div className="moduleRow" key={item.id}>
                  <div>
                    <strong>
                      {item.product_name} / {item.plan_name} / {item.offer_name}
                    </strong>
                    <span>
                      /{item.product_slug} /{item.plan_slug} /{item.offer_slug} ·{" "}
                      {item.offer_type} · {item.quantity} × {rupiah(item.unit_amount)}
                    </span>
                  </div>
                  <strong>{rupiah(item.line_total)}</strong>
                </div>
              ))}
            </div>
          </section>

          <section className="card dashboardSection">
            <p className="eyebrow">PAYMENT HISTORY (READ-ONLY)</p>
            <h2>Payments ({payments.length})</h2>
            <div className="moduleList">
              {payments.length === 0 && (
                <div className="moduleRow">
                  <span className="muted">Belum ada payment untuk order ini.</span>
                </div>
              )}
              {payments.map((payment) => (
                <div className="moduleRow" key={payment.id}>
                  <div>
                    <strong>{payment.payment_reference}</strong>
                    <span>
                      {payment.status} · {payment.provider_code} ·{" "}
                      {rupiah(payment.amount)} · {dateTime(payment.created_at)}
                    </span>
                  </div>
                  <Link
                    href={`/admin/payments/${encodeURIComponent(payment.payment_reference)}`}
                    className="secondaryButton smallButton"
                  >
                    Detail
                  </Link>
                </div>
              ))}
            </div>
          </section>

          <Link href="/admin/orders" className="secondaryButton">
            Kembali ke Orders
          </Link>
        </>
      )}
    </AppShell>
  );
}
