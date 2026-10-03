"use client";

import Link from "next/link";
import { use, useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { AdminContentLoading } from "@/components/admin-content-loading";
import { AppShell } from "@/components/app-shell";
import { AuthUser, getMe } from "@/lib/api";
import {
  CommerceOrder,
  OrderStatus,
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

function statusPill(status: OrderStatus): string {
  if (status === "PAID") return "online";
  if (status === "DRAFT" || status === "AWAITING_PAYMENT") return "pending";
  return "offline";
}

function paymentStatusPill(status: CommercePayment["status"]): string {
  if (status === "PAID") return "online";
  if (status === "INITIATED" || status === "PENDING") return "pending";
  return "offline";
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
  const [ownerPassword, setOwnerPassword] = useState("");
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
    action: (orderId: number, proof: string) => Promise<{ data: CommerceOrder }>,
    okMessage: string,
  ) {
    if (!order) return;
    if (ownerPassword.length === 0) {
      setError("Password OWNER wajib diisi.");
      return;
    }
    const proof = ownerPassword;
    setError("");
    setSuccess("");
    setBusy(true);
    try {
      const response = await action(order.id, proof);
      setOrder(response.data);
      setSuccess(okMessage);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Transisi status gagal.");
    } finally {
      setOwnerPassword("");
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
          {error}
        </div>
      )}
      {success && (
        <div className="successBox" role="status">
          {success}
        </div>
      )}

      {order && (
        <>
          <section className="pageHeaderRow">
            <div>
              <p className="eyebrow">COMMERCE / ORDER</p>
              <h1 className="mono">{order.order_reference}</h1>
              <p className="muted">
                {order.status} · {rupiah(order.total_amount)}
              </p>
            </div>
          </section>

          <section className="inlineStats">
            <div className="inlineStat">
              <span>Status</span>
              <strong>{order.status}</strong>
            </div>
            <div className="inlineStat">
              <span>Subtotal</span>
              <strong>{rupiah(order.subtotal_amount)}</strong>
            </div>
            <div className="inlineStat isSuccess">
              <span>Total</span>
              <strong>{rupiah(order.total_amount)}</strong>
            </div>
            <div className="inlineStat">
              <span>Dibuat</span>
              <strong>{dateTime(order.created_at)}</strong>
            </div>
          </section>

          <section className="opsSplit">
            <section className="card cardDense">
              <div className="panelHeading">
                <div>
                  <p className="eyebrow">ORDER</p>
                  <h2>Identitas Order</h2>
                </div>
                <span
                  className={`pill tableBadge ${statusPill(order.status)}`}
                >
                  {order.status}
                </span>
              </div>

              <div className="moduleList">
                <div className="moduleRow">
                  <span>Reference</span>
                  <strong className="mono">{order.order_reference}</strong>
                </div>
                <div className="moduleRow">
                  <span>Status</span>
                  <span
                    className={`pill tableBadge ${statusPill(order.status)}`}
                  >
                    {order.status}
                  </span>
                </div>
                <div className="moduleRow">
                  <span>Customer</span>
                  <Link
                    href={`/admin/customers/${order.customer.id}`}
                    className="secondaryButton smallButton"
                  >
                    #{order.customer.id} ·{" "}
                    {order.customer.telegram_username
                      ? `@${order.customer.telegram_username}`
                      : `Telegram ${order.customer.telegram_user_id}`}
                  </Link>
                </div>
                <div className="moduleRow">
                  <span>Currency</span>
                  <strong className="mono">{order.currency}</strong>
                </div>
                <div className="moduleRow">
                  <span>Subtotal / Total</span>
                  <strong className="mono">
                    {rupiah(order.subtotal_amount)} / {rupiah(order.total_amount)}
                  </strong>
                </div>
              </div>
            </section>

            <section className="card cardDense">
              <div className="panelHeading">
                <div>
                  <p className="eyebrow">TIMELINE</p>
                  <h2>Waktu Order</h2>
                </div>
              </div>

              <div className="moduleList">
                <div className="moduleRow">
                  <span>Dibuat</span>
                  <strong className="muted">{dateTime(order.created_at)}</strong>
                </div>
                <div className="moduleRow">
                  <span>Disubmit</span>
                  <strong className="muted">
                    {dateTime(order.submitted_at)}
                  </strong>
                </div>
                <div className="moduleRow">
                  <span>Dibatalkan</span>
                  <strong className="muted">
                    {dateTime(order.cancelled_at)}
                  </strong>
                </div>
              </div>
            </section>
          </section>

          {isOwner &&
            (order.status === "DRAFT" ||
              order.status === "AWAITING_PAYMENT") && (
              <section className="card cardDense">
                <div className="panelHeading">
                  <div>
                    <p className="eyebrow">AKSI ORDER</p>
                    <h2>Transisi Status</h2>
                  </div>
                  <span className="panelMeta">OWNER only</span>
                </div>

                <div className="adminForm adminFormDense">
                  <label htmlFor="owner-password">Password OWNER saat ini</label>
                  <input
                    id="owner-password"
                    type="password"
                    value={ownerPassword}
                    onChange={(e) => setOwnerPassword(e.target.value)}
                    autoComplete="current-password"
                    disabled={busy}
                  />
                </div>

                {order.status === "DRAFT" && (
                  <div className="botActions">
                    <button
                      type="button"
                      disabled={busy || ownerPassword.length === 0}
                      onClick={() =>
                        runTransition(
                          submitOrder,
                          "Order disubmit ke AWAITING_PAYMENT."
                        )
                      }
                    >
                      Submit ke Pembayaran
                    </button>
                  </div>
                )}

                <div className="adminForm adminFormDense dangerZone">
                  <label>Batalkan Order</label>
                  <p className="fieldHint">
                    Order yang dibatalkan tidak dapat dilanjutkan kembali.
                  </p>
                  <button
                    type="button"
                    className="dangerButton"
                    disabled={busy || ownerPassword.length === 0}
                    onClick={() =>
                      runTransition(cancelOrder, "Order dibatalkan.")
                    }
                  >
                    {busy ? "Memproses..." : "Batalkan Order"}
                  </button>
                </div>
              </section>
            )}

          <section className="card cardTable">
            <div className="tableToolbar">
              <div className="panelHeading">
                <div>
                  <p className="eyebrow">ITEM SNAPSHOT (IMMUTABLE)</p>
                  <h2>Items</h2>
                </div>
                <span className="panelMeta">{order.items.length} item</span>
              </div>
            </div>

            <div className="dataTableWrap">
              <table className="dataTable">
                <thead>
                  <tr>
                    <th>Product</th>
                    <th>Plan</th>
                    <th>Offer</th>
                    <th data-align="right">Qty</th>
                    <th data-align="right">Unit</th>
                    <th data-align="right">Line Total</th>
                  </tr>
                </thead>

                <tbody>
                  {order.items.length === 0 && (
                    <tr>
                      <td colSpan={6}>
                        <div className="emptyState">
                          <strong>Belum ada item.</strong>
                          <span>Order ini belum memiliki item snapshot.</span>
                        </div>
                      </td>
                    </tr>
                  )}

                  {order.items.map((item) => (
                    <tr key={item.id}>
                      <td>
                        <strong>{item.product_name}</strong>
                        <small className="mono">/{item.product_slug}</small>
                      </td>
                      <td>
                        <strong>{item.plan_name}</strong>
                        <small className="mono">/{item.plan_slug}</small>
                      </td>
                      <td>
                        <strong>{item.offer_name}</strong>
                        <small>
                          {item.offer_type} · <span className="mono">/{item.offer_slug}</span>
                        </small>
                      </td>
                      <td data-align="right" className="mono">
                        {item.quantity}
                      </td>
                      <td data-align="right" className="mono">
                        {rupiah(item.unit_amount)}
                      </td>
                      <td data-align="right" className="mono">
                        {rupiah(item.line_total)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="card cardTable">
            <div className="tableToolbar">
              <div className="panelHeading">
                <div>
                  <p className="eyebrow">PAYMENT HISTORY (READ-ONLY)</p>
                  <h2>Payments</h2>
                </div>
                <span className="panelMeta">{payments.length} item</span>
              </div>
            </div>

            <div className="dataTableWrap">
              <table className="dataTable">
                <thead>
                  <tr>
                    <th>Reference</th>
                    <th>Provider</th>
                    <th data-align="right">Amount</th>
                    <th>Status</th>
                    <th>Dibuat</th>
                    <th>Aksi</th>
                  </tr>
                </thead>

                <tbody>
                  {payments.length === 0 && (
                    <tr>
                      <td colSpan={6}>
                        <div className="emptyState">
                          <strong>Belum ada payment.</strong>
                          <span>Belum ada payment untuk order ini.</span>
                        </div>
                      </td>
                    </tr>
                  )}

                  {payments.map((payment) => (
                    <tr key={payment.id}>
                      <td>
                        <strong className="mono">
                          {payment.payment_reference}
                        </strong>
                      </td>
                      <td className="muted">{payment.provider_code}</td>
                      <td data-align="right" className="mono">
                        {rupiah(payment.amount)}
                      </td>
                      <td>
                        <span
                          className={`pill tableBadge ${paymentStatusPill(payment.status)}`}
                        >
                          {payment.status}
                        </span>
                      </td>
                      <td className="muted">{dateTime(payment.created_at)}</td>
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

          <div className="botActions">
            <Link href="/admin/orders" className="secondaryButton">
              Kembali ke Orders
            </Link>
          </div>
        </>
      )}
    </AppShell>
  );
}
