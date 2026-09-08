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
  PaymentSummary,
  getAuditLogs,
  getBots,
  getDashboard,
  getMe,
  getPaymentSummary,
} from "@/lib/api";

export default function Home() {
  const router = useRouter();

  const [user, setUser] = useState<AuthUser | null>(null);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [bots, setBots] = useState<BotData[]>([]);
  const [logs, setLogs] = useState<AuditLog[]>([]);

  const [paymentSummary, setPaymentSummary] = useState<PaymentSummary | null>(null);

  useEffect(() => {
    Promise.all([
      getMe(),
      getDashboard(),
      getBots(),
      getAuditLogs(),
      getPaymentSummary(),
    ])
      .then(([me, dashboard, botList, auditLogs, paymentSum]) => {
        setUser(me.data);
        setSummary(dashboard.data);
        setBots(botList.data);
        setLogs(auditLogs.data);
        setPaymentSummary(paymentSum.data);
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
      title="Dashboard Overview"
      subtitle={`Selamat datang kembali, ${user.username}`}
    >
      {/* ── Stats Grid (Windmill style with icon badges) ── */}
      <section className="statsGrid">
        <div className="statCard">
          <div className="statIconBadge blue">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <rect x="3" y="11" width="18" height="10" rx="2" />
              <circle cx="12" cy="5" r="2" />
              <path d="M12 7v4" />
            </svg>
          </div>
          <div>
            <span>Total Bot</span>
            <strong>{summary.bots.total}</strong>
          </div>
        </div>

        <div className="statCard">
          <div className="statIconBadge green">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14" />
              <polyline points="22 4 12 14.01 9 11.01" />
            </svg>
          </div>
          <div>
            <span>Online</span>
            <strong>{summary.bots.online}</strong>
          </div>
        </div>

        <div className="statCard">
          <div className="statIconBadge red">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <circle cx="12" cy="12" r="10" />
              <line x1="15" y1="9" x2="9" y2="15" />
              <line x1="9" y1="9" x2="15" y2="15" />
            </svg>
          </div>
          <div>
            <span>Offline</span>
            <strong>{summary.bots.offline}</strong>
          </div>
        </div>

        <div className="statCard">
          <div className="statIconBadge amber">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
              <circle cx="9" cy="7" r="4" />
              <path d="M23 21v-2a4 4 0 0 0-3-3.87" />
              <path d="M16 3.13a4 4 0 0 1 0 7.75" />
            </svg>
          </div>
          <div>
            <span>Admin Aktif</span>
            <strong>{summary.admins_active}</strong>
          </div>
        </div>

        <div className="statCard">
          <div className="statIconBadge purple">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <rect x="2" y="3" width="20" height="14" rx="2" ry="2" />
              <line x1="8" y1="21" x2="16" y2="21" />
              <line x1="12" y1="17" x2="12" y2="21" />
            </svg>
          </div>
          <div>
            <span>Session Aktif</span>
            <strong>{summary.sessions_active}</strong>
          </div>
        </div>

        <div className="statCard">
          <div className="statIconBadge teal">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
              <polyline points="14 2 14 8 20 8" />
              <line x1="16" y1="13" x2="8" y2="13" />
              <line x1="16" y1="17" x2="8" y2="17" />
            </svg>
          </div>
          <div>
            <span>Audit Log</span>
            <strong>{summary.audit_logs_total}</strong>
          </div>
        </div>
      </section>
<section className="grid dashboardSection">
  <section className="card">
    <h2>System Health</h2>
    <div className="moduleList">
      <div className="moduleRow">
        <span>Online</span>
        <strong>{summary?.bots.online ?? 0}</strong>
      </div>
      <div className="moduleRow">
        <span>Offline</span>
        <strong>{summary?.bots.offline ?? 0}</strong>
      </div>
      <div className="moduleRow">
        <span>Degraded</span>
        <strong>{summary?.bots.degraded ?? 0}</strong>
      </div>
    </div>
  </section>
  <section className="card">
    <h2>Revenue Overview</h2>
    <div className="moduleList">
      <div className="moduleRow">
        <span>Approved Revenue</span>
        <strong>{paymentSummary?.revenue_approved ?? 0}</strong>
      </div>
      <div className="moduleRow">
        <span>Pending Manual Claims</span>
        <strong>{paymentSummary?.manual_claims_pending ?? 0}</strong>
      </div>
    </div>
  </section>
</section>
      {/* ── Windmill-style Announcement Banner ── */}
      <section className="bannerCard">
        <div>
          <p className="eyebrow" style={{ color: "#a5b4fc" }}>ANALYTICS FEATURE</p>
          <h2>Revenue Analytics & Performance</h2>
          <p>
            Pantau omzet penjualan, konversi paket VIP, dan retensi subscriber secara real-time.
          </p>
        </div>
        <Link href="/analytics" className="button" style={{ background: "#fff", color: "#1d4ed8", flexShrink: 0 }}>
          Lihat Analytics →
        </Link>
      </section>

      {/* ── Two column sections ── */}
      <div className="grid dashboardSection">
        <section className="card">
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "12px" }}>
            <p className="eyebrow">REGISTRY</p>
            <Link href="/bots" style={{ fontSize: "11.5px", color: "var(--brand)" }}>
              Kelola Semua →
            </Link>
          </div>
          <h2>Managed Bots</h2>

          <div className="moduleList">
            {bots.length === 0 ? (
              <p className="muted" style={{ fontSize: "12.5px" }}>Belum ada bot terdaftar.</p>
            ) : (
              bots.map((bot) => (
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
              ))
            )}
          </div>
        </section>

        <section className="card">
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "12px" }}>
            <p className="eyebrow">MONITORING</p>
            <Link href="/audit-logs" style={{ fontSize: "11.5px", color: "var(--brand)" }}>
              Lihat Log →
            </Link>
          </div>
          <h2>Aktivitas Terbaru</h2>

          <div className="moduleList">
            {logs.length === 0 ? (
              <p className="muted" style={{ fontSize: "12.5px" }}>Belum ada aktivitas tercatat.</p>
            ) : (
              logs.slice(0, 6).map((log) => (
                <div className="moduleRow" key={log.id}>
                  <div>
                    <strong>{log.description ?? log.action}</strong>
                    <span>
                      {log.action} ·{" "}
                      {new Date(log.created_at).toLocaleString("id-ID")}
                    </span>
                  </div>
                </div>
              ))
            )}
          </div>
        </section>
      </div>
    </AppShell>
  );
}