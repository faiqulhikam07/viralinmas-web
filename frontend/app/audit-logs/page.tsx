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

  useEffect(() => {
    const searchParams = new URLSearchParams(window.location.search);
    const rawUserId = searchParams.get("user_id");
    const isValid = rawUserId && /^\d+$/.test(rawUserId) && Number(rawUserId) > 0;
    const parsedUserId = isValid ? Number(rawUserId) : null;

    if (parsedUserId) {
      setFilteredUserId(parsedUserId);
    }

    Promise.all([getMe(), getAuditLogs(parsedUserId ?? undefined)])
      .then(([me, auditLogs]) => {
        setUser(me.data);
        setLogs(auditLogs.data);
      })
      .catch(() => router.replace("/login"));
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
            href="/audit-logs"
            className="secondaryButton smallButton"
          >
            Semua Audit Log
          </Link>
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
