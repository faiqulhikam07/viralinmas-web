"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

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

  useEffect(() => {
    Promise.all([getMe(), getAuditLogs()])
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
      <section className="card">
        <p className="eyebrow">ACTIVITY HISTORY</p>
        <h2>50 Aktivitas Terakhir</h2>

        <div className="moduleList">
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