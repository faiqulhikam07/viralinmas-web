"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";

import { AppShell } from "@/components/app-shell";
import {
  AuthUser,
  AuditLog,
  BotData,
  DashboardSummary,
  getAuditLogs,
  getBots,
  getDashboard,
  getMe,
} from "@/lib/api";

export default function Home() {
  const router = useRouter();

  const [user, setUser] = useState<AuthUser | null>(null);
  const [summary, setSummary] =
    useState<DashboardSummary | null>(null);
  const [bots, setBots] = useState<BotData[]>([]);
  const [logs, setLogs] = useState<AuditLog[]>([]);

  useEffect(() => {
    Promise.all([
      getMe(),
      getDashboard(),
      getBots(),
      getAuditLogs(),
    ])
      .then(([me, dashboard, botList, auditLogs]) => {
        setUser(me.data);
        setSummary(dashboard.data);
        setBots(botList.data);
        setLogs(auditLogs.data);
      })
      .catch(() => router.replace("/login"));
  }, [router]);

  if (!user || !summary) {
    return (
      <main className="loadingPage">
        Memuat dashboard...
      </main>
    );
  }

  return (
    <AppShell
      user={user}
      title="Dashboard"
      subtitle={`Selamat datang, ${user.username}`}
    >
      <section className="statsGrid">
        <div className="statCard">
          <span>Total Bot</span>
          <strong>{summary.bots.total}</strong>
        </div>

        <div className="statCard">
          <span>Online</span>
          <strong>{summary.bots.online}</strong>
        </div>

        <div className="statCard">
          <span>Offline</span>
          <strong>{summary.bots.offline}</strong>
        </div>

        <div className="statCard">
          <span>Admin Aktif</span>
          <strong>{summary.admins_active}</strong>
        </div>

        <div className="statCard">
          <span>Session Aktif</span>
          <strong>{summary.sessions_active}</strong>
        </div>

        <div className="statCard">
          <span>Audit Log</span>
          <strong>{summary.audit_logs_total}</strong>
        </div>
      </section>

      <section className="card dashboardSection">
        <p className="eyebrow">NEW FEATURE</p>
        <h2>Revenue Analytics</h2>
        <p>
          Dashboard analitik pendapatan dengan grafik omzet, performa paket VIP, dan retensi pelanggan.
        </p>
        <Link href="/analytics" className="button">
          Lihat Analytics
        </Link>
      </section>

      <section className="card dashboardSection">
        <p className="eyebrow">BOT REGISTRY</p>
        <h2>Managed Bots</h2>

        <div className="moduleList">
          {bots.map((bot) => (
            <div className="moduleRow" key={bot.id}>
              <div>
                <strong>{bot.name}</strong>
                <span>
                  {bot.bot_key} · {bot.bot_type}
                </span>
              </div>

              <span className={`pill ${bot.status}`}>
                {bot.status}
              </span>
            </div>
          ))}
        </div>
      </section>

      <section className="card dashboardSection">
        <p className="eyebrow">RECENT ACTIVITY</p>
        <h2>Aktivitas Terbaru</h2>

        <div className="moduleList">
          {logs.slice(0, 8).map((log) => (
            <div className="moduleRow" key={log.id}>
              <div>
                <strong>
                  {log.description ?? log.action}
                </strong>

                <span>
                  {log.action} ·{" "}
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