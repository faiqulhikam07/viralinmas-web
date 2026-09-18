/* PUB-008 demo fixture: synthetic data ONLY.
 * Never import admin API helpers, never call any backend, never mutate.
 * All values are dummy and must never be treated as real data.
 */

export type DemoStatCard = {
  key: string;
  label: string;
  value: string;
  hint: string;
};

export type DemoTransaction = {
  code: string;
  package: string;
  amount: string;
  status: "Lunas" | "Menunggu" | "Kedaluwarsa";
};

export type DemoPackage = {
  name: string;
  members: string;
  price: string;
  status: string;
};

export const DEMO_STAT_CARDS: DemoStatCard[] = [
  { key: "members", label: "Member VIP (simulasi)", value: "1.248", hint: "12 paket aktif" },
  { key: "revenue", label: "Transaksi bulan ini (simulasi)", value: "Rp186 jt", hint: "342 transaksi" },
  { key: "pending", label: "Menunggu pembayaran (simulasi)", value: "17", hint: "perlu verifikasi admin" },
  { key: "broadcast", label: "Broadcast terkirim (simulasi)", value: "96%", hint: "28 kampanye" },
];

export const DEMO_TRANSACTIONS: DemoTransaction[] = [
  { code: "TRX-DEMO-001", package: "VIP Bulanan", amount: "Rp75.000", status: "Lunas" },
  { code: "TRX-DEMO-002", package: "VIP Tahunan", amount: "Rp750.000", status: "Lunas" },
  { code: "TRX-DEMO-003", package: "VIP Bulanan", amount: "Rp75.000", status: "Menunggu" },
  { code: "TRX-DEMO-004", package: "VIP Trial 7 Hari", amount: "Rp25.000", status: "Kedaluwarsa" },
  { code: "TRX-DEMO-005", package: "VIP Bulanan", amount: "Rp75.000", status: "Lunas" },
];

export const DEMO_PACKAGES: DemoPackage[] = [
  { name: "VIP Trial 7 Hari", members: "312 member", price: "Rp25.000", status: "Aktif" },
  { name: "VIP Bulanan", members: "764 member", price: "Rp75.000", status: "Aktif" },
  { name: "VIP Tahunan", members: "172 member", price: "Rp750.000", status: "Aktif" },
];
