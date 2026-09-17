"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Area,
  AreaChart,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { AppShell } from "@/components/app-shell";
import {
  AnalyticsOverviewResponse,
  AuditLog,
  AuthUser,
  PaymentSummary,
  PaymentTransaction,
  getAnalyticsOverview,
  getAuditLogs,
  getHealth,
  getMe,
  getPaymentSummary,
  getPaymentTransactions,
} from "@/lib/api";
import {
  TelegramActionSummary,
  getTelegramActionSummary,
} from "@/lib/telegram-actions";

const PACKAGE_COLORS = ["#8b5cf6", "#6366f1", "#38bdf8", "#64748b"];

function currency(value: number | null | undefined) {
  return new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency: "IDR",
    maximumFractionDigits: 0,
  }).format(value ?? 0);
}

function dateTime(value: string | null | undefined) {
  if (!value) return "-";
  return new Date(value).toLocaleString("id-ID", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function statusClass(status: string | null) {
  if (status === "approved" || status === "completed") return "online";
  if (status === "pending" || status === "processing" || status === "planned") {
    return "degraded";
  }
  return "offline";
}

function shortStatus(status: string | null) {
  if (!status) return "unknown";
  return status.replaceAll("_", " ");
}

type DashboardData = {
  analytics: AnalyticsOverviewResponse | null;
  payment: PaymentSummary | null;
  transactions: PaymentTransaction[];
  auditLogs: AuditLog[];
  telegram: TelegramActionSummary | null;
  health: "ok" | "degraded" | "unknown";
};

const EMPTY_DATA: DashboardData = {
  analytics: null,
  payment: null,
  transactions: [],
  auditLogs: [],
  telegram: null,
  health: "unknown",
};

export default function DashboardPage() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [data, setData] = useState<DashboardData>(EMPTY_DATA);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;

    async function loadDashboard() {
      try {
        const me = await getMe();
        const [analytics, payment, transactions, auditLogs, telegram, health] =
          await Promise.allSettled([
            getAnalyticsOverview("monthly"),
            getPaymentSummary(),
            getPaymentTransactions({ page: 1, limit: 7 }),
            getAuditLogs(),
            getTelegramActionSummary(),
            getHealth(),
          ]);

        if (!active) return;
        setUser(me.data);
        setData({
          analytics: analytics.status === "fulfilled" ? analytics.value.data : null,
          payment: payment.status === "fulfilled" ? payment.value.data : null,
          transactions: transactions.status === "fulfilled" ? transactions.value.data : [],
          auditLogs: auditLogs.status === "fulfilled" ? auditLogs.value.data.slice(0, 6) : [],
          telegram: telegram.status === "fulfilled" ? telegram.value.data : null,
          health: health.status === "fulfilled" ? health.value.data.status : "unknown",
        });
        if ([analytics, payment, transactions, auditLogs, telegram, health].some((result) => result.status === "rejected")) {
          setError("Sebagian data dashboard belum tersedia. Panel tetap menampilkan data yang berhasil dimuat.");
        }
      } catch (loadError) {
        if (!active) return;
        setError(loadError instanceof Error ? loadError.message : "Dashboard gagal dimuat.");
        router.replace("/login");
      } finally {
        if (active) setLoading(false);
      }
    }

    loadDashboard();
    return () => {
      active = false;
    };
  }, [router]);

  const packageData = useMemo(() => {
    const packages = data.analytics?.package_performance.data ?? [];
    return packages.slice(0, 4).map((item) => ({
      name: item.package_name,
      value: item.transaction_count,
    }));
  }, [data.analytics]);

  if (loading || !user) {
    return <main className="loadingPage">Memuat dashboard...</main>;
  }

  const analytics = data.analytics;
  const payment = data.payment;
  const telegram = data.telegram;
  const chartData = (analytics?.revenue_chart.data ?? []).slice(-30);
  const activeMembers = payment?.entitlements_active ?? analytics?.summary.active_members ?? 0;
  const openSupport = payment?.manual_claims_pending ?? 0;
  const attentionCount =
    (payment?.transactions_pending ?? 0) +
    (payment?.manual_claims_pending ?? 0) +
    (telegram?.failed ?? 0);

  return (
    <AppShell
      user={user}
      title="Dashboard"
      subtitle="Ringkasan kondisi operasional VIRALINMAS"
    >
      {error && <div className="errorBox">{error}</div>}

      <div className="dashboardTopbar">
        <div className="systemHealth">
          <span className={`healthDot ${data.health === "ok" ? "online" : "degraded"}`} />
          <span>System Health</span>
          <strong>{data.health === "ok" ? "Operational" : "Needs review"}</strong>
        </div>
        <span className="dashboardPeriod">Monthly overview</span>
      </div>

      <section className="dashboardKpiGrid" aria-label="Key performance indicators">
        <div className="dashboardKpi">
          <span>Total Users</span>
          <strong>{payment?.users_total ?? 0}</strong>
          <small>registered users</small>
        </div>
        <div className="dashboardKpi">
          <span>Active Members</span>
          <strong>{activeMembers}</strong>
          <small>active entitlements</small>
        </div>
        <div className="dashboardKpi">
          <span>Revenue</span>
          <strong>{currency(payment?.revenue_approved ?? analytics?.summary.total_revenue)}</strong>
          <small>approved payments</small>
        </div>
        <div className="dashboardKpi">
          <span>Open Support</span>
          <strong>{openSupport}</strong>
          <small>pending manual claims</small>
        </div>
      </section>

      <section className="dashboardMainGrid">
        <div className="card dashboardPanel revenuePanel">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">REVENUE & TRANSACTIONS</p>
              <h2>Revenue overview</h2>
            </div>
            <span className="panelMeta">30 hari terakhir</span>
          </div>
          <div className="dashboardChart">
            {chartData.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData}>
                  <defs>
                    <linearGradient id="revenueFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="var(--chart-1)" stopOpacity={0.28} />
                      <stop offset="100%" stopColor="var(--chart-1)" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <XAxis dataKey="date" tickFormatter={(value) => new Date(value).toLocaleDateString("id-ID", { day: "numeric", month: "short" })} />
                  <YAxis tickFormatter={(value) => `${Math.round(value / 1000000)}jt`} width={40} />
                  <Tooltip formatter={(value) => currency(Number(value))} />
                  <Area type="monotone" dataKey="revenue" stroke="var(--chart-1)" fill="url(#revenueFill)" strokeWidth={2} />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="emptyState">Belum ada data revenue untuk periode ini.</div>
            )}
          </div>
        </div>

        <div className="card dashboardPanel distributionPanel">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">MEMBERSHIP MIX</p>
              <h2>Package distribution</h2>
            </div>
          </div>
          <div className="donutWrap">
            {packageData.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={packageData} dataKey="value" nameKey="name" innerRadius={54} outerRadius={78} paddingAngle={3}>
                    {packageData.map((item, index) => <Cell key={item.name} fill={PACKAGE_COLORS[index % PACKAGE_COLORS.length]} />)}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <div className="emptyState">Belum ada data paket.</div>
            )}
            <div className="donutTotal"><strong>{activeMembers}</strong><span>active members</span></div>
          </div>
          <div className="legendList">
            {packageData.map((item, index) => (
              <div className="legendItem" key={item.name}>
                <span style={{ background: PACKAGE_COLORS[index % PACKAGE_COLORS.length] }} />
                <span>{item.name}</span>
                <strong>{item.value}</strong>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="dashboardSecondaryGrid">
        <div className="card dashboardPanel attentionPanel">
          <div className="panelHeading">
            <div><p className="eyebrow">OPERATIONS</p><h2>Needs attention</h2></div>
            <span className="countBadge">{attentionCount}</span>
          </div>
          <div className="attentionList">
            <Link href="/admin/payment" className="attentionItem"><span className="attentionIcon amber">↗</span><span><strong>Pending payments</strong><small>{payment?.transactions_pending ?? 0} waiting for review</small></span></Link>
            <Link href="/admin/payment/support" className="attentionItem"><span className="attentionIcon purple">!</span><span><strong>Support waiting</strong><small>{openSupport} manual claims pending</small></span></Link>
            <Link href="/admin/telegram-actions" className="attentionItem"><span className="attentionIcon red">×</span><span><strong>Failed Telegram actions</strong><small>{telegram?.failed ?? 0} actions need retry</small></span></Link>
          </div>
        </div>
        <div className="card dashboardPanel growthPanel">
          <div className="panelHeading"><div><p className="eyebrow">MEMBERS</p><h2>Member growth</h2></div><span className="panelMeta">This month</span></div>
          <strong className="growthValue">+{analytics?.summary.total_transactions ?? 0}</strong>
          <span className="muted">transactions recorded</span>
          <div className="miniBars" aria-hidden="true">{(analytics?.retention.data ?? []).slice(-8).map((item, index) => <i key={`${item.period}-${index}`} style={{ height: `${Math.max(18, Math.min(100, item.new_users * 5))}%` }} />)}</div>
        </div>
      </section>

      <section className="dashboardBottomGrid">
        <div className="card dashboardPanel activityPanel">
          <div className="panelHeading"><div><p className="eyebrow">AUDIT TRAIL</p><h2>Recent activity</h2></div><Link href="/admin/audit-logs" className="panelLink">Lihat semua</Link></div>
          <div className="activityList">
            {data.auditLogs.length ? data.auditLogs.map((item) => <div className="activityItem" key={item.id}><span className="activityDot" /><div><strong>{item.action.replaceAll("_", " ")}</strong><small>{item.description ?? item.resource_type ?? "System activity"} · {dateTime(item.created_at)}</small></div></div>) : <div className="emptyState">Belum ada aktivitas audit.</div>}
          </div>
        </div>
        <div className="card dashboardPanel transactionsPanel">
          <div className="panelHeading"><div><p className="eyebrow">PAYMENT ACTIVITY</p><h2>Recent transactions</h2></div><Link href="/admin/payment" className="panelLink">Lihat semua</Link></div>
          <div className="transactionTableWrap">
            <table className="transactionTable">
              <thead><tr><th>Transaction</th><th>Package</th><th>Amount</th><th>Status</th></tr></thead>
              <tbody>{data.transactions.length ? data.transactions.map((item) => <tr key={item.id}><td><strong>{item.transaction_code ?? `#${item.id}`}</strong><small>User {item.user_id ?? "-"}</small></td><td>{item.package_label ?? item.package_type ?? "-"}</td><td>{currency(item.harga_bayar)}</td><td><span className={`pill ${statusClass(item.status)}`}>{shortStatus(item.status)}</span></td></tr>) : <tr><td colSpan={4} className="emptyState">Belum ada transaksi.</td></tr>}</tbody>
            </table>
          </div>
        </div>
      </section>
    </AppShell>
  );
}
