"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { CustomerAppShell } from "@/components/customer-app-shell";
import {
  CustomerMe,
  CustomerRentalEntitlement,
  formatDate,
  getCustomerMe,
  listCustomerRentalEntitlements,
  statusLabel,
  statusPillClass,
} from "@/lib/customer-portal";

function LoadingPage() {
  return (
    <main className="loadingPage">
      <span className="spinner" /> Memuat rental...
    </main>
  );
}

function AuthRequired() {
  return (
    <main className="loadingPage" style={{ flexDirection: "column", gap: "1rem", textAlign: "center" }}>
      <div className="errorBox" role="alert">
        Anda perlu masuk melalui Telegram untuk membuka portal.
      </div>
      <Link href="/app" className="secondaryButton">
        Login di Portal
      </Link>
    </main>
  );
}

export default function CustomerRentalsPage() {
  const [user, setUser] = useState<CustomerMe | null>(null);
  const [entitlements, setEntitlements] = useState<CustomerRentalEntitlement[]>([]);
  const [loading, setLoading] = useState(true);
  const [authError, setAuthError] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const [me, response] = await Promise.all([
          getCustomerMe(),
          listCustomerRentalEntitlements(),
        ]);
        if (!cancelled) {
          setUser(me.data);
          setEntitlements(response.data);
        }
      } catch (caught) {
        if (!cancelled) {
          const requestError = caught as { status?: number };
          if (requestError.status === 401) {
            setAuthError(true);
          } else {
            setError(
              caught instanceof Error
                ? caught.message
                : "Gagal memuat rental entitlement.",
            );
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
  if (!user) {
    return (
      <main className="loadingPage">
        <div className="errorBox" role="alert">
          {error || "Rental entitlement tidak dapat dimuat."}
        </div>
      </main>
    );
  }

  return (
    <CustomerAppShell user={user}>
      <div className="pageIntro">
        <p className="subtitle">
          Masa akses rental dari purchase yang terverifikasi PAID.
        </p>
      </div>

      {error && <div className="errorBox" role="alert">{error}</div>}

      <section className="card dashboardSection">
        <div className="tableToolbar">
          <h2>Rental ({entitlements.length})</h2>
        </div>
        {entitlements.length === 0 ? (
          <div className="tableEmpty">
            Belum ada rental entitlement dari purchase yang terverifikasi PAID.
          </div>
        ) : (
          <div className="moduleList">
            {entitlements.map((entitlement) => (
              <article className="moduleRow" key={entitlement.entitlement_reference}>
                <div style={{ width: "100%" }}>
                  <div style={{ display: "flex", gap: "0.5rem", alignItems: "center", flexWrap: "wrap" }}>
                    <strong>{entitlement.product_name} — {entitlement.plan_name}</strong>
                    <span className={`pill ${statusPillClass(entitlement.entitlement_status)}`}>
                      {statusLabel(entitlement.entitlement_status)}
                    </span>
                  </div>
                  <span>
                    {entitlement.offer_name} · {entitlement.duration_days} hari · Order {entitlement.order_reference}
                  </span>
                  <div style={{ marginTop: "0.75rem", display: "grid", gap: "0.25rem" }}>
                    <span>Mulai: {formatDate(entitlement.starts_at)}</span>
                    <span>Berakhir: {formatDate(entitlement.expires_at)}</span>
                    <span>Dibeli: {formatDate(entitlement.purchased_at)}</span>
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
    </CustomerAppShell>
  );
}
