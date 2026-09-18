"use client";

import Link from "next/link";
import { useState } from "react";
import { PublicShell } from "@/components/public-shell";
import {
  DEMO_PACKAGES,
  DEMO_STAT_CARDS,
  DEMO_TRANSACTIONS,
  DemoTransaction,
} from "@/lib/demo-fixture";
import homeStyles from "../page.module.css";
import styles from "./page.module.css";

const STATUS_FILTERS = ["Semua", "Lunas", "Menunggu", "Kedaluwarsa"] as const;

type StatusFilter = (typeof STATUS_FILTERS)[number];

function statusClass(status: DemoTransaction["status"]): string {
  if (status === "Lunas") return styles.statusPaid;
  if (status === "Menunggu") return styles.statusPending;
  return styles.statusExpired;
}

export default function DemoPage() {
  const [filter, setFilter] = useState<StatusFilter>("Semua");

  const transactions =
    filter === "Semua"
      ? DEMO_TRANSACTIONS
      : DEMO_TRANSACTIONS.filter((item) => item.status === filter);

  return (
    <PublicShell>
      <section className={homeStyles.hero}>
        <div className={homeStyles.heroContent}>
          <div className={homeStyles.eyebrow}>
            <span aria-hidden="true">🧪</span>
            <span>Demo · Data Simulasi · Tidak Nyata</span>
          </div>
          <h1>Demo Payment Bot</h1>
          <p className={homeStyles.heroSubtitle}>
            Gambaran antarmuka Payment Bot memakai <strong>data dummy</strong>.
            Tidak ada login, order, pembayaran, atau aksi nyata di halaman ini —
            semua tampilan hanya simulasi lokal.
          </p>
          <div className={homeStyles.heroActions}>
            <Link href="/products/payment-bot" className={homeStyles.secondaryBtn}>
              Lihat Produk Asli
            </Link>
          </div>
        </div>
      </section>

      <section className={homeStyles.section}>
        <div className={homeStyles.sectionHeader}>
          <p>RINGKASAN SIMULASI</p>
          <h2>Statistik Contoh</h2>
        </div>
        <div className={homeStyles.productGrid}>
          {DEMO_STAT_CARDS.map((card) => (
            <div key={card.key} className={homeStyles.productCard}>
              <span className={homeStyles.productBadge}>Simulasi</span>
              <h3>{card.value}</h3>
              <p>
                {card.label} · {card.hint}
              </p>
            </div>
          ))}
        </div>
      </section>

      <section className={homeStyles.section}>
        <div className={homeStyles.sectionHeader}>
          <p>TRANSAKSI SIMULASI</p>
          <h2>Contoh Transaksi Dummy</h2>
        </div>
        <div className={styles.filterRow} role="group" aria-label="Filter status transaksi">
          {STATUS_FILTERS.map((option) => (
            <button
              key={option}
              type="button"
              onClick={() => setFilter(option)}
              aria-pressed={filter === option}
              className={
                filter === option ? styles.filterBtnActive : styles.filterBtn
              }
            >
              {option}
            </button>
          ))}
        </div>
        <div className={styles.tableWrap}>
          <table className={styles.demoTable}>
            <thead>
              <tr>
                <th>Kode</th>
                <th>Paket</th>
                <th>Nominal</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {transactions.map((item) => (
                <tr key={item.code}>
                  <td>{item.code}</td>
                  <td>{item.package}</td>
                  <td>{item.amount}</td>
                  <td>
                    <span className={statusClass(item.status)}>
                      {item.status} (simulasi)
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className={homeStyles.section}>
        <div className={homeStyles.sectionHeader}>
          <p>PAKET SIMULASI</p>
          <h2>Contoh Paket & Member Dummy</h2>
        </div>
        <div className={homeStyles.offerGrid}>
          {DEMO_PACKAGES.map((item) => (
            <div key={item.name} className={homeStyles.offerCard}>
              <h3>{item.name}</h3>
              <p>
                {item.members} · {item.price} · {item.status} (simulasi)
              </p>
            </div>
          ))}
        </div>
      </section>
    </PublicShell>
  );
}
