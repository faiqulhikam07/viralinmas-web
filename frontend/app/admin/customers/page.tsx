"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import { AuthUser, getMe } from "@/lib/api";
import { Customer, listCustomers } from "@/lib/customer";

export default function AdminCustomersPage() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [customers, setCustomers] = useState<Customer[]>([]);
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
          const response = await listCustomers();
          if (!cancelled) setCustomers(response.data);
        } catch (e) {
          if (!cancelled) {
            setError(e instanceof Error ? e.message : "Gagal memuat customers.");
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

  if (loading || !user) {
    return <main className="loadingPage">Memuat customers...</main>;
  }

  return (
    <AppShell
      user={user}
      title="Customers"
      subtitle="Identitas customer commerce VIRALINMAS (Telegram-native)"
    >
      {error && (
        <div className="errorBox" role="alert">
          {error}
        </div>
      )}

      <section className="card dashboardSection">
        <p className="eyebrow">CUSTOMER LIST</p>
        <h2>Semua Customer ({customers.length})</h2>

        <div className="moduleList">
          {customers.length === 0 && !error && (
            <div className="moduleRow">
              <span className="muted">Belum ada customer terdaftar.</span>
            </div>
          )}
          {customers.map((customer) => (
            <div className="moduleRow" key={customer.id}>
              <div>
                <strong>
                  {customer.telegram_username
                    ? `@${customer.telegram_username}`
                    : `ID ${customer.telegram_user_id}`}
                </strong>
                <span>
                  Telegram ID {customer.telegram_user_id}
                  {customer.email ? ` · ${customer.email}` : " · tanpa email"}
                </span>
              </div>
              <div className="botActions">
                <span
                  className={`pill ${customer.is_active ? "online" : "offline"}`}
                >
                  {customer.is_active ? "Aktif" : "Nonaktif"}
                </span>
                <Link
                  href={`/admin/customers/${customer.id}`}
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
