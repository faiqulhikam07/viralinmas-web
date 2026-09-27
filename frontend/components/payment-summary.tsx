"use client";

import Link from "next/link";
import { PaymentSummary } from "@/lib/api";

function rupiah(value: number | null | undefined) {
  if (value === null || value === undefined) return "-";

  return new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency: "IDR",
    maximumFractionDigits: 0,
  }).format(value);
}

function IconTransactions() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <rect x="1" y="4" width="22" height="16" rx="2" ry="2" />
      <line x1="1" y1="10" x2="23" y2="10" />
    </svg>
  );
}

function IconRevenue() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <line x1="12" y1="1" x2="12" y2="23" />
      <path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6" />
    </svg>
  );
}

function IconMembers() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
      <circle cx="9" cy="7" r="4" />
      <path d="M23 21v-2a4 4 0 0 0-3-3.87" />
      <path d="M16 3.13a4 4 0 0 1 0 7.75" />
    </svg>
  );
}

function IconPackages() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <line x1="16.5" y1="9.4" x2="7.5" y2="4.21" />
      <path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z" />
      <polyline points="3.27 6.96 12 12.01 20.73 6.96" />
      <line x1="12" y1="22.08" x2="12" y2="12" />
    </svg>
  );
}

function IconAlertTriangle() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
      <line x1="12" y1="9" x2="12" y2="13" />
      <line x1="12" y1="17" x2="12.01" y2="17" />
    </svg>
  );
}

function IconClock() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="12" cy="12" r="10" />
      <polyline points="12 6 12 12 16 14" />
    </svg>
  );
}

function IconXCircle() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="12" cy="12" r="10" />
      <line x1="15" y1="9" x2="9" y2="15" />
      <line x1="9" y1="9" x2="15" y2="15" />
    </svg>
  );
}

function IconFileText() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
      <polyline points="14 2 14 8 20 8" />
      <line x1="16" y1="13" x2="8" y2="13" />
      <line x1="16" y1="17" x2="8" y2="17" />
      <polyline points="10 9 9 9 8 9" />
    </svg>
  );
}

export function PaymentAttentionStrip({
  pendingTransactions,
  processingTransactions,
  rejectedTotal,
  manualClaimsPending,
}: {
  pendingTransactions: number;
  processingTransactions: number;
  rejectedTotal: number;
  manualClaimsPending: number;
}) {
  const items = [
    { count: pendingTransactions, label: "Pending", href: "/admin/payment", icon: <IconAlertTriangle />, variant: "amber" as const },
    { count: processingTransactions, label: "Processing", href: "/admin/payment", icon: <IconClock />, variant: "blue" as const },
    { count: rejectedTotal, label: "Rejected", href: "/admin/payment", icon: <IconXCircle />, variant: "red" as const },
    { count: manualClaimsPending, label: "Manual Claims", href: "/admin/payment/manual-claims", icon: <IconFileText />, variant: "purple" as const },
  ];

  const visible = items.filter((i) => i.count > 0);

  if (visible.length === 0) {
    return (
      <div className="attentionStrip">
        <span style={{ color: "var(--tone-success)" }}>✓</span>
        <span>Tidak ada item yang perlu perhatian.</span>
      </div>
    );
  }

  return (
    <div className="attentionStrip">
      {visible.map((item) => (
        <Link key={item.label} href={item.href} className="attentionItem">
          <span className={`attentionIcon ${item.variant}`}>{item.icon}</span>
          <span>
            <strong>{item.count}</strong> {item.label}
          </span>
        </Link>
      ))}
    </div>
  );
}

export function PaymentMetricGrid({ summary }: { summary: PaymentSummary }) {
  const metrics = [
    { label: "Total Transaksi", value: summary.transactions_total, hint: "transaksi tercatat", icon: <IconTransactions />, iconVariant: "blue" as const },
    { label: "Revenue Approved", value: rupiah(summary.revenue_approved), hint: "nominal approved", icon: <IconRevenue />, iconVariant: "green" as const },
    { label: "Entitlement Aktif", value: summary.entitlements_active.toString(), hint: "akses membership aktif", icon: <IconMembers />, iconVariant: "purple" as const },
    { label: "Paket Aktif", value: summary.packages_visible.toString(), hint: "paket visible", icon: <IconPackages />, iconVariant: "amber" as const },
  ];

  return (
    <section className="metricGrid" aria-label="Ringkasan utama Payment">
      {metrics.map((m) => (
        <div key={m.label} className="metricCard">
          <div>
            <span className={`metricIcon ${m.iconVariant}`}>{m.icon}</span>
            <span className="metricLabel">{m.label}</span>
          </div>
          <strong className="metricValue">{m.value}</strong>
          <span className="metricHint">{m.hint}</span>
        </div>
      ))}
    </section>
  );
}

export function PaymentDetailList({ summary, rejectedTotal }: { summary: PaymentSummary; rejectedTotal: number }) {
  const rows = [
    { label: "Total User", value: summary.users_total.toString() },
    { label: "Transaksi Approved", value: summary.transactions_approved.toString() },
    { label: "Transaksi Processing", value: summary.transactions_processing.toString() },
    { label: "Transaksi Rejected", value: rejectedTotal.toString() },
    { label: "Total Packages", value: summary.packages_total.toString() },
    { label: "Member Links Aktif", value: summary.member_links_active.toString() },
  ];

  return (
    <section className="card dashboardSection">
      <div className="panelHeading">
        <div>
          <p className="eyebrow">DETAIL RINGKASAN</p>
          <h2>Ringkasan Operasional</h2>
        </div>
        <span className="panelMeta">Produksi read-only</span>
      </div>
      <div className="moduleList">
        {rows.map((row) => (
          <div key={row.label} className="moduleRow">
            <div>
              <strong>{row.label}</strong>
            </div>
            <strong>{row.value}</strong>
          </div>
        ))}
      </div>
    </section>
  );
}