"use client";

import Link from "next/link";
import { use, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import { AuthUser, getMe } from "@/lib/api";
import { Customer, getCustomer } from "@/lib/customer";

function dateTime(value: string | null) {
  if (!value) return "-";
  return new Date(value).toLocaleString("id-ID");
}

export default function AdminCustomerDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [customer, setCustomer] = useState<Customer | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;

    async function bootstrap() {
      try {
        const me = await getMe();
        if (cancelled) return;
        setUser(me.data);
        try {
          const response = await getCustomer(Number(id));
          if (!cancelled) setCustomer(response.data);
        } catch (e) {
          if (!cancelled) {
            setError(e instanceof Error ? e.message : "Gagal memuat customer.");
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
  }, [router, id]);

  if (loading || !user) {
    return <main className="loadingPage">Memuat customer...</main>;
  }

  return (
    <AppShell
      user={user}
      title="Customer Detail"
      subtitle="Identitas customer commerce"
    >
      {error && (
        <div className="errorBox" role="alert">
          {error}{" "}
          <Link href="/admin/customers" className="secondaryButton smallButton">
            Kembali
          </Link>
        </div>
      )}

      {customer && (
        <>
          <section className="card dashboardSection">
            <p className="eyebrow">CUSTOMER IDENTITY</p>
            <h2>
              {customer.telegram_username
                ? `@${customer.telegram_username}`
                : `Telegram ID ${customer.telegram_user_id}`}
            </h2>
            <div className="moduleList">
              <div className="moduleRow">
                <span>Internal ID</span>
                <strong>#{customer.id}</strong>
              </div>
              <div className="moduleRow">
                <span>Telegram User ID (identitas stabil)</span>
                <strong>{customer.telegram_user_id}</strong>
              </div>
              <div className="moduleRow">
                <span>Username Telegram (snapshot)</span>
                <strong>
                  {customer.telegram_username
                    ? `@${customer.telegram_username}`
                    : "-"}
                </strong>
              </div>
              <div className="moduleRow">
                <span>Email (opsional)</span>
                <strong>{customer.email ?? "-"}</strong>
              </div>
              <div className="moduleRow">
                <span>Status Akun</span>
                <strong>{customer.is_active ? "Aktif" : "Nonaktif"}</strong>
              </div>
              <div className="moduleRow">
                <span>Terdaftar</span>
                <strong>{dateTime(customer.created_at)}</strong>
              </div>
              <div className="moduleRow">
                <span>Diperbarui</span>
                <strong>{dateTime(customer.updated_at)}</strong>
              </div>
            </div>
          </section>

          <section className="card dashboardSection">
            <p className="eyebrow">COMMERCE HISTORY</p>
            <h2>Riwayat Order</h2>
            <div className="botActions">
              <Link
                href={`/admin/orders?customer_id=${customer.id}`}
                className="secondaryButton smallButton"
              >
                Lihat Orders Customer Ini
              </Link>
            </div>
            <p className="fieldHint" style={{ marginTop: "10px" }}>
              Subscription dan purchase belum tersedia di milestone ini.
            </p>
          </section>

          <Link href="/admin/customers" className="secondaryButton">
            Kembali ke Customers
          </Link>
        </>
      )}
    </AppShell>
  );
}
