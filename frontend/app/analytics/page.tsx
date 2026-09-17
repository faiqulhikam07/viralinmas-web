"use client";

/* eslint-disable @typescript-eslint/no-explicit-any */

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  BarChart,
  Bar,
  LineChart,
  Line,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";

import { AppShell } from "@/components/app-shell";
import {
  AuthUser,
  getAnalyticsOverview,
  getMe,
  type AnalyticsOverviewResponse,
} from "@/lib/api";

const COLORS = ["#3b82f6", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6"];

export default function AnalyticsPage() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [analytics, setAnalytics] = useState<AnalyticsOverviewResponse | null>(null);
  const [period, setPeriod] = useState<"daily" | "weekly" | "monthly">("monthly");
  const [loading, setLoading] = useState(true);
  const [dataError, setDataError] = useState("");

  const loadAnalytics = async () => {
    setDataError("");
    let me;
    try {
      me = await getMe();
    } catch (error) {
      console.error("Analytics auth check failed:", error);
      router.replace("/login");
      return;
    }
    setUser(me.data);

    try {
      const analyticsData = await getAnalyticsOverview(period);
      setAnalytics(analyticsData.data);
    } catch (error) {
      console.error("Failed to load analytics:", error);
      setDataError(
        error instanceof Error ? error.message : "Data analytics gagal dimuat."
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAnalytics();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [period, router]);

  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat("id-ID", {
      style: "currency",
      currency: "IDR",
      minimumFractionDigits: 0,
    }).format(value);
  };

  if (loading || !user) {
    return (
      <main className="loadingPage">
        Memuat analytics...
      </main>
    );
  }

  return (
    <AppShell
      user={user}
      title="Revenue Analytics"
      subtitle="Dashboard analitik pendapatan dan performa bisnis"
    >
      {dataError || !analytics ? (
        <div className="errorBox" role="alert">
          {dataError || "Data analytics belum tersedia."}{" "}
          <button type="button" onClick={loadAnalytics}>
            Coba lagi
          </button>
        </div>
      ) : null}
      {/* Period Selector */}
      <div className="segmented" role="group" aria-label="Periode analitik">
        {(["daily", "weekly", "monthly"] as const).map((option) => (
          <button
            key={option}
            type="button"
            onClick={() => setPeriod(option)}
            aria-pressed={period === option}
            className={
              period === option
                ? "segmentedItem segmentedItemActive"
                : "segmentedItem"
            }
          >
            {option === "daily" ? "Harian" : option === "weekly" ? "Mingguan" : "Bulanan"}
          </button>
        ))}
      </div>

      {/* Summary Cards */}
      {analytics ? (
        <>
      <section className="statsGrid">
        <div className="statCard">
          <span>Total Revenue</span>
          <strong>{formatCurrency(analytics.summary.total_revenue)}</strong>
        </div>

        <div className="statCard">
          <span>Total Transaksi</span>
          <strong>{analytics.summary.total_transactions}</strong>
        </div>

        <div className="statCard">
          <span>Member Aktif</span>
          <strong>{analytics.summary.active_members}</strong>
        </div>

        <div className="statCard">
          <span>Rata-rata Transaksi</span>
          <strong>{formatCurrency(analytics.summary.average_transaction_value)}</strong>
        </div>

        <div className="statCard">
          <span>Revenue Hari Ini</span>
          <strong>{formatCurrency(analytics.summary.revenue_today)}</strong>
        </div>

        <div className="statCard">
          <span>Revenue Bulan Ini</span>
          <strong>{formatCurrency(analytics.summary.revenue_this_month)}</strong>
        </div>
      </section>

      {/* Revenue Chart */}
      <section className="card dashboardSection">
        <p className="eyebrow">REVENUE OVER TIME</p>
        <h2>Grafik Pendapatan</h2>

        <div className="chartBox">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={analytics.revenue_chart.data}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis
                dataKey="date"
                tickFormatter={(value) => {
                  const date = new Date(value);
                  return period === "daily"
                    ? date.toLocaleDateString("id-ID", { day: "numeric", month: "short" })
                    : period === "weekly"
                    ? date.toLocaleDateString("id-ID", { day: "numeric", month: "short" })
                    : date.toLocaleDateString("id-ID", { month: "short", year: "2-digit" });
                }}
              />
              <YAxis
                tickFormatter={(value) => formatCurrency(value)}
              />
              <Tooltip
                formatter={(value: any) => typeof value === 'number' ? formatCurrency(value) : "-"}
                labelFormatter={(value: any) => value ? new Date(value).toLocaleDateString("id-ID") : "-"}
              />
              <Legend />
              <Line
                type="monotone"
                dataKey="revenue"
                stroke="#3b82f6"
                strokeWidth={2}
                name="Revenue"
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </section>

      {/* Package Performance */}
      <section className="card dashboardSection">
        <p className="eyebrow">PACKAGE PERFORMANCE</p>
        <h2>Performa Paket VIP</h2>

        <div className="chartBox">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={analytics.package_performance.data}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="package_name" />
              <YAxis tickFormatter={(value) => formatCurrency(value)} />
              <Tooltip formatter={(value: any) => typeof value === 'number' ? formatCurrency(value) : "-"} />
              <Legend />
              <Bar dataKey="total_revenue" fill="#3b82f6" name="Total Revenue" />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="cardSubsection">
          <h3>Top Performing Packages</h3>
          {analytics.package_performance.data.length ? (
            <div className="moduleList">
              {analytics.package_performance.data.map((pkg) => (
                <div className="moduleRow" key={pkg.package_id}>
                  <div>
                    <strong>{pkg.package_name}</strong>
                    <span>
                      {pkg.transaction_count} transaksi · {pkg.percentage.toFixed(1)}% dari total
                    </span>
                  </div>
                  <span className="pill">{formatCurrency(pkg.total_revenue)}</span>
                </div>
              ))}
            </div>
          ) : (
            <div className="emptyState">Belum ada performa paket untuk periode ini.</div>
          )}
        </div>
      </section>

      {/* Transaction Status */}
      <section className="card dashboardSection">
        <p className="eyebrow">TRANSACTION STATUS</p>
        <h2>Status Transaksi</h2>

        <div className="chartBox">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={analytics.transaction_status.data}
                cx="50%"
                cy="50%"
                labelLine={false}
                label={({ name, value }) => {
                  const total = analytics.transaction_status.data.reduce((sum, item) => sum + item.count, 0);
                  const percentage = total > 0 ? (value / total * 100) : 0;
                  return `${name}: ${percentage.toFixed(0)}%`;
                }}
                outerRadius={80}
                fill="#8884d8"
                dataKey="count"
              >
                {analytics.transaction_status.data.map((entry, index) => (
                  <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                ))}
              </Pie>
              <Tooltip formatter={(value: any) => typeof value === 'number' ? value : "-"} />
            </PieChart>
          </ResponsiveContainer>
        </div>

        <div className="cardSubsection">
          {analytics.transaction_status.data.length ? (
            <div className="moduleList">
              {analytics.transaction_status.data.map((status) => (
                <div className="moduleRow" key={status.status}>
                  <div>
                    <strong>{status.status.toUpperCase()}</strong>
                    <span>{status.count} transaksi</span>
                  </div>
                  <span className="pill">{formatCurrency(status.total_revenue)}</span>
                </div>
              ))}
            </div>
          ) : (
            <div className="emptyState">Belum ada data status transaksi.</div>
          )}
        </div>
      </section>

      {/* Retention Data */}
      <section className="card dashboardSection">
        <p className="eyebrow">CUSTOMER RETENTION</p>
        <h2>Retensi Pelanggan</h2>

        <div className="chartBox">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={analytics.retention.data}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="period" />
              <YAxis />
              <Tooltip />
              <Legend />
              <Line
                type="monotone"
                dataKey="new_users"
                stroke="#3b82f6"
                strokeWidth={2}
                name="New Users"
              />
              <Line
                type="monotone"
                dataKey="returning_users"
                stroke="#10b981"
                strokeWidth={2}
                name="Returning Users"
              />
              <Line
                type="monotone"
                dataKey="retention_rate"
                stroke="#f59e0b"
                strokeWidth={2}
                name="Retention Rate (%)"
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </section>
        </>
      ) : null}
    </AppShell>
  );
}