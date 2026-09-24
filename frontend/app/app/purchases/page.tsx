"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { CustomerAppShell } from "@/components/customer-app-shell";
import {
  CustomerMe,
  CustomerSourceEntitlement,
  customerDownloadUrl,
  formatDate,
  getCustomerMe,
  listCustomerSourceEntitlements,
  statusLabel,
  statusPillClass,
} from "@/lib/customer-portal";

function LoadingPage() {
  return (
    <main className="loadingPage">
      <span className="spinner" /> Memuat entitlement source code...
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

export default function CustomerPurchasesPage() {
  const [user, setUser] = useState<CustomerMe | null>(null);
  const [entitlements, setEntitlements] = useState<CustomerSourceEntitlement[]>([]);
  const [loading, setLoading] = useState(true);
  const [authError, setAuthError] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const [me, response] = await Promise.all([
          getCustomerMe(),
          listCustomerSourceEntitlements(),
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
                : "Gagal memuat entitlement source code.",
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
          {error || "Entitlement tidak dapat dimuat."}
        </div>
      </main>
    );
  }

  return (
    <CustomerAppShell user={user}>
      <div className="pageIntro">
        <p className="subtitle">
          Purchase SOURCE_CODE dan versi artifact yang diberikan kepada akun Anda.
        </p>
      </div>

      {error && <div className="errorBox" role="alert">{error}</div>}

      <section className="card dashboardSection">
        <div className="tableToolbar">
          <h2>Source Code ({entitlements.length})</h2>
        </div>
        {entitlements.length === 0 ? (
          <div className="tableEmpty">
            Belum ada entitlement SOURCE_CODE dari purchase yang terverifikasi PAID.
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
                    {entitlement.offer_name} · Order {entitlement.order_reference} · Dibeli {formatDate(entitlement.purchased_at)}
                  </span>
                  <div style={{ marginTop: "0.75rem" }}>
                    <strong>Versi yang diberikan</strong>
                    {entitlement.releases.length === 0 ? (
                      <p style={{ color: "var(--muted-foreground)", marginTop: "0.35rem" }}>
                        Belum ada artifact tersanitasi yang tersedia untuk entitlement ini.
                      </p>
                    ) : (
                      <div className="moduleList" style={{ marginTop: "0.5rem" }}>
                        {entitlement.releases.map((release) => (
                          <div className="moduleRow" key={release.release_reference}>
                            <div>
                              <strong>Versi {release.version}</strong>
                              <span>
                                Rilis {formatDate(release.released_at)}
                                {release.checksum_sha256
                                  ? ` · SHA-256 ${release.checksum_sha256}`
                                  : ""}
                              </span>
                            </div>
                            {release.download_available && release.download_url ? (
                              <a
                                className="secondaryButton smallButton"
                                href={customerDownloadUrl(release.download_url)}
                              >
                                Download
                              </a>
                            ) : (
                              <button className="secondaryButton smallButton" disabled type="button">
                                Storage belum tersedia
                              </button>
                            )}
                          </div>
                        ))}
                      </div>
                    )}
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
