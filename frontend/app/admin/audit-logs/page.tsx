"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import Link from "next/link";

import { AppShell } from "@/components/app-shell";
import {
  AuditLog,
  AuthUser,
  getAuditLogs,
  getMe,
} from "@/lib/api";

export default function AuditLogsPage() {
  const router = useRouter();

  const [user, setUser] = useState<AuthUser | null>(null);
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [filteredUserId, setFilteredUserId] = useState<number | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const searchParams = new URLSearchParams(window.location.search);
    const rawUserId = searchParams.get("user_id");
    const isValid = rawUserId && /^\d+$/.test(rawUserId) && Number(rawUserId) > 0;
    const parsedUserId = isValid ? Number(rawUserId) : null;

    if (parsedUserId) {
      setFilteredUserId(parsedUserId);
    }

    async function loadInitial() {
      let me;
      try {
        me = await getMe();
      } catch {
        router.replace("/login");
        return;
      }
      setUser(me.data);
      try {
        const auditLogs = await getAuditLogs(parsedUserId ?? undefined);
        setLogs(auditLogs.data);
      } catch (loadError) {
        setError(
          loadError instanceof Error
            ? loadError.message
            : "Data audit log gagal dimuat."
        );
      }
    }
    loadInitial();
  }, [router]);

  if (!user) {
    return (
      <main className="loadingPage">
        Memuat audit log...
      </main>
    );
  }

  return (
    <AppShell
      user={user}
      title="Audit Log"
      subtitle="Riwayat aktivitas Web Management"
    >
      {filteredUserId && (
        <div style={{
          padding: "13px 15px",
          marginBottom: "18px",
          border: "1px solid #bfdbfe",
          borderRadius: "10px",
          background: "#eff6ff",
          color: "#1e40af",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
        }}>
          <span>
            Menampilkan audit log untuk User ID {filteredUserId}
          </span>

          <Link
            href="/admin/audit-logs"
            className="secondaryButton smallButton"
          >
            Semua Audit Log
          </Link>
        </div>
      )}

      {error && (
        <div className="errorBox" role="alert">
          {error}
        </div>
      )}

      <section className="card">
        <p className="eyebrow">ACTIVITY HISTORY</p>
        <h2>
          {filteredUserId
            ? `Audit User ID ${filteredUserId}`
            : `${logs.length} Aktivitas Terakhir`}
        </h2>

        <div className="moduleList">
          {logs.length === 0 && (
            <div className="moduleRow">
              <span className="muted">
                Tidak ada audit log.
              </span>
            </div>
          )}

          {logs.map((log) => (
            <div className="moduleRow" key={log.id}>
              <div>
                <strong>
                  {log.description ?? log.action}
                </strong>

                <span>
                  {log.action}
                  {log.resource_type
                    ? ` · ${log.resource_type}`
                    : ""}
                  {log.resource_id
                    ? ` · ID ${log.resource_id}`
                    : ""}
                </span>

                <span>
                  {new Date(
                    log.created_at
                  ).toLocaleString("id-ID")}
                </span>
              </div>
            </div>
          ))}
        </div>
      </section>
    </AppShell>
  );
}
