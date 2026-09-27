"use client";

import Link from "next/link";
import { FormEvent, Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

import { AdminContentLoading } from "@/components/admin-content-loading";
import { AppShell } from "@/components/app-shell";
import { Select } from "@/components/select";
import { AuthUser, getMe } from "@/lib/api";
import {
  CommerceOrder,
  OrderStatus,
  createOrder,
  listOrders,
  newRequestId,
  rupiah,
} from "@/lib/commerce-orders";
import {
  ManagePlan,
  ManageProduct,
  listManagePlans,
  listManageProducts,
} from "@/lib/catalog-manage";
import { Customer, listCustomers } from "@/lib/customer";

function statusPill(status: OrderStatus): string {
  if (status === "PAID") return "online";
  if (status === "DRAFT" || status === "AWAITING_PAYMENT") return "pending";
  return "offline";
}

export default function AdminOrdersPage() {
  return (
    <Suspense
      fallback={
        <AppShell
          user={null}
          title="Orders"
          subtitle="Commerce orders VIRALINMAS (quote-based, tanpa payment gateway)"
        >
          <AdminContentLoading label="Orders" rows={4} />
        </AppShell>
      }
    >
      <AdminOrdersContent />
    </Suspense>
  );
}

function AdminOrdersContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [orders, setOrders] = useState<CommerceOrder[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [customerFilter, setCustomerFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [customers, setCustomers] = useState<Customer[]>([]);
  const [products, setProducts] = useState<ManageProduct[]>([]);
  const [plans, setPlans] = useState<ManagePlan[]>([]);
  const [formCustomer, setFormCustomer] = useState("");
  const [formProduct, setFormProduct] = useState("");
  const [formPlan, setFormPlan] = useState("");
  const [formOffer, setFormOffer] = useState("");
  const [formQty, setFormQty] = useState("1");
  const [formAmount, setFormAmount] = useState("");

  const isOwner = user?.role === "OWNER";

  async function loadOrders(status: string, customerId: string) {
    const response = await listOrders({
      status: (status || undefined) as OrderStatus | undefined,
      customer_id: customerId ? Number(customerId) : undefined,
    });
    setOrders(response.data);
  }

  useEffect(() => {
    let cancelled = false;

    async function bootstrap() {
      try {
        const me = await getMe();
        if (cancelled) return;
        setUser(me.data);
        const presetCustomer = searchParams.get("customer_id") ?? "";
        if (presetCustomer) setCustomerFilter(presetCustomer);
        try {
          await loadOrders("", presetCustomer);
          if (me.data.role === "OWNER") {
            const [customerList, productList] = await Promise.all([
              listCustomers(),
              listManageProducts(),
            ]);
            if (cancelled) return;
            setCustomers(customerList.data);
            setProducts(productList.data);
          }
        } catch (e) {
          if (!cancelled) {
            setError(e instanceof Error ? e.message : "Gagal memuat orders.");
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
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [router]);

  useEffect(() => {
    let cancelled = false;
    async function loadPlans() {
      if (!formProduct) {
        setPlans([]);
        setFormPlan("");
        setFormOffer("");
        return;
      }
      try {
        const response = await listManagePlans(Number(formProduct));
        if (cancelled) return;
        setPlans(response.data);
        setFormPlan("");
        setFormOffer("");
      } catch (e) {
        if (!cancelled) {
          setError(e instanceof Error ? e.message : "Gagal memuat plans.");
        }
      }
    }
    if (user?.role === "OWNER") loadPlans();
    return () => {
      cancelled = true;
    };
  }, [formProduct, user]);

  const selectedPlan = plans.find((plan) => String(plan.id) === formPlan);

  async function applyFilter(e: FormEvent) {
    e.preventDefault();
    setError("");
    try {
      await loadOrders(statusFilter, customerFilter);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Gagal memuat orders.");
    }
  }

  async function submitCreate(e: FormEvent) {
    e.preventDefault();
    setError("");
    setSuccess("");
    setSaving(true);
    try {
      const response = await createOrder({
        customer_id: Number(formCustomer),
        request_id: newRequestId(),
        items: [
          {
            product_id: Number(formProduct),
            plan_id: Number(formPlan),
            offer_id: Number(formOffer),
            quantity: Number(formQty),
            unit_amount: Number(formAmount),
          },
        ],
      });
      setFormCustomer("");
      setFormProduct("");
      setFormPlan("");
      setFormOffer("");
      setFormQty("1");
      setFormAmount("");
      await loadOrders(statusFilter, customerFilter);
      setSuccess(
        `Order ${response.data.order.order_reference} dibuat (${rupiah(response.data.order.total_amount)}).`,
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Gagal membuat order.");
    } finally {
      setSaving(false);
    }
  }

  if (loading || !user) {
    return (
      <AppShell
        user={user}
        title="Orders"
        subtitle="Commerce orders VIRALINMAS (quote-based, tanpa payment gateway)"
      >
        <AdminContentLoading label="Orders" rows={4} />
      </AppShell>
    );
  }

  const draftCount = orders.filter((o) => o.status === "DRAFT").length;
  const awaitingCount = orders.filter(
    (o) => o.status === "AWAITING_PAYMENT"
  ).length;
  const paidCount = orders.filter((o) => o.status === "PAID").length;

  return (
    <AppShell
      user={user}
      title="Orders"
      subtitle="Commerce orders VIRALINMAS (quote-based, tanpa payment gateway)"
    >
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

      <section className="pageHeaderRow">
        <div>
          <p className="eyebrow">COMMERCE / ORDERS</p>
          <h1>Orders</h1>
          <p className="muted">
            Commerce orders VIRALINMAS berbasis quote. Nominal adalah quote yang
            disepakati dengan customer.
          </p>
        </div>
      </section>

      <section className="inlineStats">
        <div className="inlineStat">
          <span>Total</span>
          <strong>{orders.length}</strong>
        </div>
        <div className="inlineStat">
          <span>Draft</span>
          <strong>{draftCount}</strong>
        </div>
        <div className="inlineStat isWarning">
          <span>Menunggu bayar</span>
          <strong>{awaitingCount}</strong>
        </div>
        <div className="inlineStat isSuccess">
          <span>Lunas</span>
          <strong>{paidCount}</strong>
        </div>
      </section>

      <section className="card cardTable">
        <div className="tableToolbar">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">ORDER LIST</p>
              <h2>Semua Order</h2>
            </div>
            <span className="panelMeta">{orders.length} item</span>
          </div>

          <form className="toolbarForm" onSubmit={applyFilter}>
            <label className="toolbarField">
              <span>Status</span>
              <Select
                value={statusFilter}
                onChange={setStatusFilter}
                options={[
                  { value: "", label: "Semua status" },
                  { value: "DRAFT", label: "Draft" },
                  { value: "AWAITING_PAYMENT", label: "Menunggu pembayaran" },
                  { value: "PAID", label: "Lunas" },
                  { value: "CANCELLED", label: "Dibatalkan" },
                  { value: "EXPIRED", label: "Kedaluwarsa" },
                ]}
              />
            </label>
            <label className="toolbarField">
              <span>Customer ID</span>
              <input
                type="number"
                min="1"
                value={customerFilter}
                onChange={(e) => setCustomerFilter(e.target.value)}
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
                <th>Customer</th>
                <th data-align="right">Total</th>
                <th>Status</th>
                <th>Aksi</th>
              </tr>
            </thead>

            <tbody>
              {orders.length === 0 && (
                <tr>
                  <td colSpan={5}>
                    <div className="emptyState">
                      <strong>Belum ada order.</strong>
                      <span>
                        Order baru akan muncul di sini setelah dibuat.
                      </span>
                    </div>
                  </td>
                </tr>
              )}

              {orders.map((order) => (
                <tr
                  className={order.status === "PAID" ? "isQuiet" : undefined}
                  key={order.id}
                >
                  <td>
                    <strong className="mono">{order.order_reference}</strong>
                  </td>

                  <td>
                    <strong>#{order.customer.id}</strong>
                    <small>
                      {order.customer.telegram_username
                        ? `@${order.customer.telegram_username}`
                        : `Telegram ${order.customer.telegram_user_id}`}
                    </small>
                  </td>

                  <td data-align="right" className="mono">
                    {rupiah(order.total_amount)}
                  </td>

                  <td>
                    <span
                      className={`pill tableBadge ${statusPill(order.status)}`}
                    >
                      {order.status}
                    </span>
                  </td>

                  <td>
                    <div className="botActions">
                      <Link
                        href={`/admin/orders/${order.id}`}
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

      {isOwner && (
        <section className="card cardDense">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">CREATE ORDER</p>
              <h2>Order Baru (Quote)</h2>
            </div>
            <span className="panelMeta">OWNER only</span>
          </div>

          <div className="noteBox info">
            Nominal adalah <strong>nominal quote/order</strong> yang disepakati
            dengan customer — bukan harga publik produk (belum diputuskan).
          </div>

          <form className="adminForm adminFormDense" onSubmit={submitCreate}>
            <label>
              Customer
              <Select
                value={formCustomer}
                onChange={setFormCustomer}
                options={[
                  { value: "", label: "-- Pilih customer --" },
                  ...customers.map((customer) => ({
                    value: String(customer.id),
                    label: `#${customer.id} · ${customer.telegram_username ? `@${customer.telegram_username}` : customer.telegram_user_id}`,
                  })),
                ]}
              />
            </label>
            <label>
              Product
              <Select
                value={formProduct}
                onChange={setFormProduct}
                options={[
                  { value: "", label: "-- Pilih product --" },
                  ...products
                    .filter((product) => product.is_active)
                    .map((product) => ({
                      value: String(product.id),
                      label: product.name,
                    })),
                ]}
              />
            </label>
            <label>
              Plan
              <Select
                value={formPlan}
                onChange={setFormPlan}
                options={[
                  { value: "", label: "-- Pilih plan --" },
                  ...plans
                    .filter((plan) => plan.is_active)
                    .map((plan) => ({
                      value: String(plan.id),
                      label: `${plan.code} — ${plan.name}`,
                    })),
                ]}
              />
            </label>
            <label>
              Offer
              <Select
                value={formOffer}
                onChange={setFormOffer}
                options={[
                  { value: "", label: "-- Pilih offer --" },
                  ...(selectedPlan?.offers ?? [])
                    .filter((offer) => offer.is_active)
                    .map((offer) => ({
                      value: String(offer.id),
                      label: `${offer.name} (${offer.offer_type})`,
                    })),
                ]}
              />
            </label>
            <label>
              Quantity
              <input
                type="number"
                min="1"
                max="10000"
                value={formQty}
                onChange={(e) => setFormQty(e.target.value)}
                required
                disabled={saving}
              />
            </label>
            <label>
              Nominal quote per unit (IDR)
              <input
                type="number"
                min="1"
                value={formAmount}
                onChange={(e) => setFormAmount(e.target.value)}
                placeholder="50000"
                required
                disabled={saving}
              />
            </label>
            <button type="submit" disabled={saving}>
              {saving ? "Menyimpan..." : "Buat Order (DRAFT)"}
            </button>
          </form>
        </section>
      )}
    </AppShell>
  );
}
