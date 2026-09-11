"use client";

import { PreviewShell } from "@/components/design-preview/preview-shell";
import styles from "./page.module.css";

const transactions = [
  { id: "TRX-94821", user: "Aulia Rahman", handle: "@auliarhmn", package: "Premium 30 Hari", amount: "Rp 49.000", status: "Paid", statusTone: "success", date: "Today, 10:42" },
  { id: "TRX-94820", user: "Bima Pratama", handle: "@bimaprtm", package: "Basic 7 Hari", amount: "Rp 15.000", status: "Processing", statusTone: "info", date: "Today, 10:38" },
  { id: "TRX-94819", user: "Nadia Putri", handle: "@nadiaputri", package: "Premium 30 Hari", amount: "Rp 49.000", status: "Review", statusTone: "warning", date: "Today, 10:31" },
  { id: "TRX-94818", user: "Daffa Rizky", handle: "@daffarzky", package: "Basic 7 Hari", amount: "Rp 15.000", status: "Failed", statusTone: "danger", date: "Today, 10:27" },
  { id: "TRX-94817", user: "Salsa Amalia", handle: "@salsaamalia", package: "Premium 30 Hari", amount: "Rp 49.000", status: "Paid", statusTone: "success", date: "Today, 10:19" },
];

const attention = [
  { label: "2 transactions need review", detail: "Ambiguous delivery state", tone: "warning" },
  { label: "Media Bot latency elevated", detail: "Last heartbeat 2m ago", tone: "danger" },
];

const systemStatus = [
  { name: "Payment Bot", detail: "Last heartbeat 14 sec ago", state: "Operational", tone: "success" },
  { name: "Media Bot", detail: "Last heartbeat 21 sec ago", state: "Operational", tone: "success" },
  { name: "Database", detail: "Primary connection healthy", state: "Operational", tone: "success" },
  { name: "Queue worker", detail: "2 jobs processing", state: "Processing", tone: "info" },
];

export default function DesignPreviewDashboard() {
  return (
    <PreviewShell title="Dashboard" action={<button className={styles.dateButton} type="button">Last 30 days <span>⌄</span></button>}>
      <div className={styles.headingRow}>
        <div><p className={styles.eyebrow}>OVERVIEW</p><h1>Dashboard</h1><p className={styles.subheading}>A clear view of what needs attention across your operations.</p></div>
        <div className={styles.updated}>Updated <strong>just now</strong></div>
      </div>

      <section className={styles.metrics} aria-label="Key metrics">
        <Metric label="Revenue" value="Rp 18,4M" detail="+12.8% vs previous period" tone="positive" />
        <Metric label="Transactions" value="1,284" detail="+8.4% vs previous period" tone="positive" />
        <Metric label="Active access" value="3,426" detail="98.2% of paid users" tone="neutral" />
        <Metric label="Users" value="24,891" detail="+7.8% vs previous period" tone="positive" />
      </section>

      <section className={styles.twoColumn}>
        <div className={styles.panel}>
          <div className={styles.panelHeading}><div><h2>Needs attention</h2><p>Items that may need owner review.</p></div><span className={styles.count}>2</span></div>
          <div className={styles.attentionList}>{attention.map((item) => <div className={styles.attentionItem} key={item.label}><span className={`${styles.signal} ${styles[item.tone]}`} /><div><strong>{item.label}</strong><span>{item.detail}</span></div><button type="button">View</button></div>)}</div>
        </div>
        <div className={styles.panel}>
          <div className={styles.panelHeading}><div><h2>System status</h2><p>Current service health.</p></div><span className={styles.live}><i /> Live</span></div>
          <div className={styles.statusList}>{systemStatus.map((item) => <div className={styles.statusItem} key={item.name}><div><strong>{item.name}</strong><span>{item.detail}</span></div><span className={`${styles.statusText} ${styles[item.tone]}`}>{item.state}</span></div>)}</div>
        </div>
      </section>

      <section className={`${styles.panel} ${styles.tablePanel}`}>
        <div className={styles.panelHeading}><div><h2>Recent transactions</h2><p>Latest payment activity across your workspace.</p></div><button className={styles.textButton} type="button">View all transactions <span>→</span></button></div>
        <div className={styles.tableWrap}><table><thead><tr><th>TRANSACTION</th><th>USER</th><th>PACKAGE</th><th>AMOUNT</th><th>STATUS</th><th>CREATED</th></tr></thead><tbody>{transactions.map((transaction) => <tr key={transaction.id}><td><strong>{transaction.id}</strong></td><td><div className={styles.userCell}><span className={styles.avatar}>{transaction.user.split(" ").map((word) => word[0]).join("")}</span><span><strong>{transaction.user}</strong><small>{transaction.handle}</small></span></div></td><td>{transaction.package}</td><td><strong>{transaction.amount}</strong></td><td><span className={`${styles.badge} ${styles[transaction.statusTone]}`}>{transaction.status}</span></td><td>{transaction.date}</td></tr>)}</tbody></table></div>
      </section>
    </PreviewShell>
  );
}

function Metric({ label, value, detail, tone }: { label: string; value: string; detail: string; tone: "positive" | "neutral" }) {
  return <article className={styles.metric}><span className={styles.metricLabel}>{label}</span><strong>{value}</strong><span className={`${styles.metricDetail} ${tone === "positive" ? styles.positive : ""}`}>{tone === "positive" && "↑ "}{detail}</span></article>;
}
