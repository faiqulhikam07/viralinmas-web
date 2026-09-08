"use client";

import Link from "next/link";
import {
  FormEvent,
  useEffect,
  useState,
} from "react";
import { useRouter } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import {
  AuthUser,
  ManualClaim,
  MemberLink,
  PaymentSummary,
  PaymentTransaction,
  PaymentUser,
  VipEntitlement,
  VipPackage,
  getMe,
  getPaymentEntitlements,
  getPaymentManualClaims,
  getPaymentMemberLinks,
  getPaymentPackages,
  getPaymentSummary,
  getPaymentTransactions,
  getPaymentUsers,
} from "@/lib/api";

type Tab =
  | "transactions"
  | "users"
  | "packages"
  | "entitlements"
  | "links"
  | "claims";

const PAGE_SIZE = 20;

const controlStyle = {
  width: "100%",
  padding: "12px 13px",
  border: "1px solid #e2e8f0",
  borderRadius: "10px",
  background: "#fff",
};

function rupiah(value: number | null) {
  if (value === null) return "-";

  return new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency: "IDR",
    maximumFractionDigits: 0,
  }).format(value);
}

function dateTime(value: string | null) {
  if (!value) return "-";

  return new Date(value).toLocaleString("id-ID");
}

function totalFromMeta(
  meta: Record<string, unknown>
) {
  const total = meta.total;

  return typeof total === "number"
    ? total
    : Number(total ?? 0);
}

function transactionPill(status: string | null) {
  if (status === "approved") return "online";
  if (status === "pending") return "degraded";
  if (status === "processing") return "unknown";
  return "offline";
}

export default function PaymentPage() {
  const router = useRouter();

  const [user, setUser] =
    useState<AuthUser | null>(null);

  const [summary, setSummary] =
    useState<PaymentSummary | null>(null);

  const [rejectedTotal, setRejectedTotal] =
    useState(0);

  const [transactions, setTransactions] =
    useState<PaymentTransaction[]>([]);

  const [users, setUsers] =
    useState<PaymentUser[]>([]);

  const [packages, setPackages] =
    useState<VipPackage[]>([]);

  const [entitlements, setEntitlements] =
    useState<VipEntitlement[]>([]);

  const [links, setLinks] =
    useState<MemberLink[]>([]);

  const [claims, setClaims] =
    useState<ManualClaim[]>([]);

  const [tab, setTab] =
    useState<Tab>("transactions");

  const [error, setError] = useState("");

  const [txPage, setTxPage] = useState(1);
  const [txTotal, setTxTotal] = useState(0);
  const [txQuery, setTxQuery] = useState("");
  const [txStatus, setTxStatus] = useState("");

  const [userPage, setUserPage] = useState(1);
  const [userTotal, setUserTotal] = useState(0);
  const [userQuery, setUserQuery] = useState("");

  const [entPage, setEntPage] = useState(1);
  const [entTotal, setEntTotal] = useState(0);
  const [entStatus, setEntStatus] = useState("");
  const [entUserId, setEntUserId] = useState("");
  const [entPackageId, setEntPackageId] =
    useState("");

  const [linkPage, setLinkPage] = useState(1);
  const [linkTotal, setLinkTotal] = useState(0);
  const [linkStatus, setLinkStatus] = useState("");
  const [linkQuery, setLinkQuery] = useState("");
  const [linkUserId, setLinkUserId] = useState("");
  const [linkPackageId, setLinkPackageId] =
    useState("");

  const [claimPage, setClaimPage] = useState(1);
  const [claimTotal, setClaimTotal] = useState(0);
  const [claimStatus, setClaimStatus] =
    useState("");
  const [claimQuery, setClaimQuery] =
    useState("");

  async function loadTransactions(
    page: number,
    query = txQuery,
    status = txStatus
  ) {
    const response = await getPaymentTransactions({
      page,
      limit: PAGE_SIZE,
      q: query || undefined,
      status: status || undefined,
    });

    setTransactions(response.data);
    setTxTotal(totalFromMeta(response.meta));
    setTxPage(page);
  }

  async function loadUsers(
    page: number,
    query = userQuery
  ) {
    const response = await getPaymentUsers({
      page,
      limit: PAGE_SIZE,
      q: query || undefined,
    });

    setUsers(response.data);
    setUserTotal(totalFromMeta(response.meta));
    setUserPage(page);
  }

  async function loadEntitlements(
    page: number
  ) {
    const response = await getPaymentEntitlements({
      page,
      limit: PAGE_SIZE,
      status: entStatus || undefined,
      userId: entUserId
        ? Number(entUserId)
        : undefined,
      packageId: entPackageId
        ? Number(entPackageId)
        : undefined,
    });

    setEntitlements(response.data);
    setEntTotal(totalFromMeta(response.meta));
    setEntPage(page);
  }

  async function loadLinks(
    page: number
  ) {
    const response = await getPaymentMemberLinks({
      page,
      limit: PAGE_SIZE,
      status: linkStatus || undefined,
      q: linkQuery || undefined,
      userId: linkUserId
        ? Number(linkUserId)
        : undefined,
      packageId: linkPackageId
        ? Number(linkPackageId)
        : undefined,
    });

    setLinks(response.data);
    setLinkTotal(totalFromMeta(response.meta));
    setLinkPage(page);
  }

  async function loadClaims(
    page: number
  ) {
    const response = await getPaymentManualClaims({
      page,
      limit: PAGE_SIZE,
      status: claimStatus || undefined,
      q: claimQuery || undefined,
    });

    setClaims(response.data);
    setClaimTotal(totalFromMeta(response.meta));
    setClaimPage(page);
  }

  useEffect(() => {
    Promise.all([
      getMe(),
      getPaymentSummary(),
      getPaymentTransactions({
        page: 1,
        limit: PAGE_SIZE,
      }),
      getPaymentTransactions({
        page: 1,
        limit: 1,
        status: "rejected",
      }),
      getPaymentUsers({
        page: 1,
        limit: PAGE_SIZE,
      }),
      getPaymentPackages(),
      getPaymentEntitlements({
        page: 1,
        limit: PAGE_SIZE,
      }),
      getPaymentMemberLinks({
        page: 1,
        limit: PAGE_SIZE,
      }),
      getPaymentManualClaims({
        page: 1,
        limit: PAGE_SIZE,
      }),
    ])
      .then(
        ([
          me,
          summaryData,
          transactionData,
          rejectedData,
          userData,
          packageData,
          entitlementData,
          linkData,
          claimData,
        ]) => {
          setUser(me.data);
          setSummary(summaryData.data);

          setTransactions(transactionData.data);
          setTxTotal(
            totalFromMeta(transactionData.meta)
          );

          setRejectedTotal(
            totalFromMeta(rejectedData.meta)
          );

          setUsers(userData.data);
          setUserTotal(
            totalFromMeta(userData.meta)
          );

          setPackages(packageData.data);

          setEntitlements(entitlementData.data);
          setEntTotal(
            totalFromMeta(entitlementData.meta)
          );

          setLinks(linkData.data);
          setLinkTotal(
            totalFromMeta(linkData.meta)
          );

          setClaims(claimData.data);
          setClaimTotal(
            totalFromMeta(claimData.meta)
          );
        }
      )
      .catch((e) => {
        setError(
          e instanceof Error
            ? e.message
            : "Gagal memuat Payment."
        );

        getMe().catch(() => {
          router.replace("/login");
        });
      });
  }, [router]);

  async function runAction(
    action: () => Promise<void>
  ) {
    setError("");

    try {
      await action();
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Permintaan gagal."
      );
    }
  }

  async function searchTransactions(
    e: FormEvent
  ) {
    e.preventDefault();
    await runAction(() => loadTransactions(1));
  }

  async function searchUsers(
    e: FormEvent
  ) {
    e.preventDefault();
    await runAction(() => loadUsers(1));
  }

  async function searchEntitlements(
    e: FormEvent
  ) {
    e.preventDefault();
    await runAction(() => loadEntitlements(1));
  }

  async function searchLinks(
    e: FormEvent
  ) {
    e.preventDefault();
    await runAction(() => loadLinks(1));
  }

  async function searchClaims(
    e: FormEvent
  ) {
    e.preventDefault();
    await runAction(() => loadClaims(1));
  }

  if (!user || !summary) {
    return (
      <main className="loadingPage">
        {error
          ? `Gagal memuat Payment: ${error}`
          : "Memuat Payment..."}
      </main>
    );
  }

  const txLastPage = Math.max(
    1,
    Math.ceil(txTotal / PAGE_SIZE)
  );

  const userLastPage = Math.max(
    1,
    Math.ceil(userTotal / PAGE_SIZE)
  );

  const entLastPage = Math.max(
    1,
    Math.ceil(entTotal / PAGE_SIZE)
  );

  const linkLastPage = Math.max(
    1,
    Math.ceil(linkTotal / PAGE_SIZE)
  );

  const claimLastPage = Math.max(
    1,
    Math.ceil(claimTotal / PAGE_SIZE)
  );

  const tabs: {
    key: Tab;
    label: string;
  }[] = [
    {
      key: "transactions",
      label: `Transactions (${txTotal})`,
    },
    {
      key: "users",
      label: `Users (${userTotal})`,
    },
    {
      key: "packages",
      label: `Packages (${packages.length})`,
    },
    {
      key: "entitlements",
      label: `Entitlements (${entTotal})`,
    },
    {
      key: "links",
      label: `Member Links (${linkTotal})`,
    },
    {
      key: "claims",
      label: `Manual Claims (${claimTotal})`,
    },
  ];

  return (
    <AppShell
      user={user}
      title="Payment"
      subtitle="Payment Bot v11 · Production-copy read-only"
    >
      {error && (
        <div className="errorBox">
          {error}
        </div>
      )}

      <section className="statsGrid">
        <div className="statCard">
          <span>Total User</span>
          <strong>{summary.users_total}</strong>
        </div>

        <div className="statCard">
          <span>Transaksi</span>
          <strong>
            {summary.transactions_total}
          </strong>
        </div>

        <div className="statCard">
          <span>Approved</span>
          <strong>
            {summary.transactions_approved}
          </strong>
        </div>

        <div className="statCard">
          <span>Rejected</span>
          <strong>{rejectedTotal}</strong>
        </div>

        <div className="statCard">
          <span>Pending</span>
          <strong>
            {summary.transactions_pending}
          </strong>
        </div>

        <div className="statCard">
          <span>Processing</span>
          <strong>
            {summary.transactions_processing}
          </strong>
        </div>

        <div className="statCard">
          <span>Paket Aktif</span>
          <strong>
            {summary.packages_visible}
          </strong>
        </div>

        <div className="statCard">
          <span>Entitlement Aktif</span>
          <strong>
            {summary.entitlements_active}
          </strong>
        </div>
      </section>

      <section className="card dashboardSection">
        <p className="eyebrow">
          PAYMENT OVERVIEW
        </p>

        <h2>Ringkasan Bisnis</h2>

        <div className="moduleList">
          <div className="moduleRow">
            <div>
              <strong>
                Revenue Approved
              </strong>
              <span>
                Total nominal transaksi approved
              </span>
            </div>

            <strong>
              {rupiah(
                summary.revenue_approved
              )}
            </strong>
          </div>

          <div className="moduleRow">
            <div>
              <strong>Total Packages</strong>
              <span>
                Seluruh paket termasuk hidden
              </span>
            </div>

            <strong>
              {summary.packages_total}
            </strong>
          </div>

          <div className="moduleRow">
            <div>
              <strong>
                Active Member Links
              </strong>
              <span>
                Provisioning member aktif
              </span>
            </div>

            <strong>
              {summary.member_links_active}
            </strong>
          </div>

          <div className="moduleRow">
            <div>
              <strong>
                Pending Manual Claims
              </strong>
              <span>
                Manual sale menunggu proses
              </span>
            </div>

            <strong>
              {summary.manual_claims_pending}
            </strong>
          </div>
        </div>
      </section>

      <section className="card dashboardSection">
        <p className="eyebrow">
          PAYMENT DATA
        </p>

        <h2>Data Payment</h2>

        <div
          className="botActions"
          style={{
            flexWrap: "wrap",
            marginBottom: "18px",
          }}
        >
          {tabs.map((item) => (
            <button
              key={item.key}
              className="secondaryButton smallButton"
              style={
                tab === item.key
                  ? {
                      background: "#eff6ff",
                      borderColor: "#93c5fd",
                      color: "#1d4ed8",
                    }
                  : undefined
              }
              onClick={() => setTab(item.key)}
            >
              {item.label}
            </button>
          ))}
        </div>

        {tab === "transactions" && (
          <>
            <form
              className="adminForm"
              onSubmit={searchTransactions}
            >
              <label>Cari transaksi</label>

              <input
                value={txQuery}
                onChange={(e) =>
                  setTxQuery(e.target.value)
                }
                placeholder="Kode transaksi, paket, promo..."
              />

              <label>Status</label>

              <select
                value={txStatus}
                onChange={(e) =>
                  setTxStatus(e.target.value)
                }
                style={controlStyle}
              >
                <option value="">
                  Semua status
                </option>
                <option value="approved">
                  Approved
                </option>
                <option value="rejected">
                  Rejected
                </option>
                <option value="pending">
                  Pending
                </option>
                <option value="processing">
                  Processing
                </option>
                <option value="cancelled">
                  Cancelled
                </option>
              </select>

              <button>
                Terapkan Filter
              </button>
            </form>

            <div className="moduleList">
              {transactions.length === 0 && (
                <div className="moduleRow">
                  <span className="muted">
                    Data tidak ditemukan.
                  </span>
                </div>
              )}

              {transactions.map(
                (transaction) => (
                  <div
                    className="moduleRow"
                    key={transaction.id}
                  >
                    <div>
                      <strong>
                        {transaction.transaction_code ??
                          `Transaction #${transaction.id}`}
                      </strong>

                      <span>
                        User{" "}
                        {transaction.user_id ?? "-"} ·{" "}
                        {transaction.package_label ??
                          transaction.package_type ??
                          "-"}
                      </span>

                      <span>
                        {rupiah(
                          transaction.harga_bayar
                        )}{" "}
                        ·{" "}
                        {dateTime(
                          transaction.created_at
                        )}
                      </span>
                    </div>

                    <div className="botActions">
                      <span
                        className={`pill ${transactionPill(
                          transaction.status
                        )}`}
                      >
                        {transaction.status ??
                          "unknown"}
                      </span>

                      <Link
                        href={`/payment/transactions/${transaction.id}`}
                        className="secondaryButton smallButton"
                      >
                        Detail
                      </Link>
                    </div>
                  </div>
                )
              )}
            </div>

            <div
              className="botActions"
              style={{
                marginTop: "18px",
                justifyContent: "space-between",
              }}
            >
              <button
                className="secondaryButton smallButton"
                disabled={txPage <= 1}
                onClick={() =>
                  runAction(() =>
                    loadTransactions(txPage - 1)
                  )
                }
              >
                Sebelumnya
              </button>

              <span className="muted">
                Halaman {txPage} / {txLastPage} ·{" "}
                {txTotal} data
              </span>

              <button
                className="secondaryButton smallButton"
                disabled={
                  txPage >= txLastPage
                }
                onClick={() =>
                  runAction(() =>
                    loadTransactions(txPage + 1)
                  )
                }
              >
                Berikutnya
              </button>
            </div>
          </>
        )}

        {tab === "users" && (
          <>
            <form
              className="adminForm"
              onSubmit={searchUsers}
            >
              <label>Cari user</label>

              <input
                value={userQuery}
                onChange={(e) =>
                  setUserQuery(e.target.value)
                }
                placeholder="Nama atau username..."
              />

              <button>Cari User</button>
            </form>

            <div className="moduleList">
              {users.length === 0 && (
                <div className="moduleRow">
                  <span className="muted">
                    User tidak ditemukan.
                  </span>
                </div>
              )}

              {users.map((paymentUser) => (
                <div
                  className="moduleRow"
                  key={paymentUser.user_id}
                >
                  <div>
                    <strong>
                      {paymentUser.first_name ??
                        "Telegram User"}
                    </strong>

                    <span>
                      {paymentUser.username
                        ? `@${paymentUser.username.replace(
                            "@",
                            ""
                          )}`
                        : "Tanpa username"}
                    </span>

                    <span>
                      ID {paymentUser.user_id} · Last
                      active{" "}
                      {dateTime(
                        paymentUser.last_active
                      )}
                    </span>
                  </div>

                  <Link
                    href={`/payment/users/${paymentUser.user_id}`}
                    className="secondaryButton smallButton"
                  >
                    Detail
                  </Link>
                </div>
              ))}
            </div>

            <div
              className="botActions"
              style={{
                marginTop: "18px",
                justifyContent: "space-between",
              }}
            >
              <button
                className="secondaryButton smallButton"
                disabled={userPage <= 1}
                onClick={() =>
                  runAction(() =>
                    loadUsers(userPage - 1)
                  )
                }
              >
                Sebelumnya
              </button>

              <span className="muted">
                Halaman {userPage} /{" "}
                {userLastPage} · {userTotal} data
              </span>

              <button
                className="secondaryButton smallButton"
                disabled={
                  userPage >= userLastPage
                }
                onClick={() =>
                  runAction(() =>
                    loadUsers(userPage + 1)
                  )
                }
              >
                Berikutnya
              </button>
            </div>
          </>
        )}

        {tab === "packages" && (
          <div className="moduleList">
            {packages.length === 0 && (
              <div className="moduleRow">
                <span className="muted">
                  Belum ada paket.
                </span>
              </div>
            )}

            {packages.map((pkg) => (
              <div
                className="moduleRow"
                key={pkg.id}
              >
                <div>
                  <strong>
                    {pkg.nama ??
                      `Paket #${pkg.id}`}
                  </strong>

                  <span>
                    {rupiah(pkg.harga)}
                  </span>

                  <span>
                    Group ID:{" "}
                    {pkg.group_id ?? "-"}
                  </span>
                </div>

                <div className="botActions">
                  <span
                    className={`pill ${
                      pkg.is_visible === 1
                        ? "online"
                        : "offline"
                    }`}
                  >
                    {pkg.is_visible === 1
                      ? "visible"
                      : "hidden"}
                  </span>

                  <Link
                    href={`/payment/packages/${pkg.id}`}
                    className="secondaryButton smallButton"
                  >
                    Detail
                  </Link>
                </div>
              </div>
            ))}
          </div>
        )}

        {tab === "entitlements" && (
          <>
            <form
              className="adminForm"
              onSubmit={searchEntitlements}
            >
              <label>Status</label>

              <select
                value={entStatus}
                onChange={(e) =>
                  setEntStatus(e.target.value)
                }
                style={controlStyle}
              >
                <option value="">
                  Semua status
                </option>
                <option value="active">
                  Active
                </option>
                <option value="revoked">
                  Revoked
                </option>
              </select>

              <label>User ID</label>

              <input
                type="number"
                value={entUserId}
                onChange={(e) =>
                  setEntUserId(e.target.value)
                }
                placeholder="Opsional"
              />

              <label>Package ID</label>

              <input
                type="number"
                value={entPackageId}
                onChange={(e) =>
                  setEntPackageId(e.target.value)
                }
                placeholder="Opsional"
              />

              <button>
                Terapkan Filter
              </button>
            </form>

            <div className="moduleList">
              {entitlements.length === 0 && (
                <div className="moduleRow">
                  <span className="muted">
                    Entitlement tidak ditemukan.
                  </span>
                </div>
              )}

              {entitlements.map((item) => {
                const displayStatus = item.is_expired
                  ? "expired"
                  : item.status;

                return (
                  <div
                    className="moduleRow"
                    key={item.id}
                  >
                    <div>
                      <strong>
                        User {item.user_id}
                      </strong>

                      <span>
                        Package #{item.package_id} ·{" "}
                        {item.source}
                      </span>

                      <span>
                        {dateTime(item.created_at)}
                      </span>

                      <span>
                        Berakhir:{" "}
                        {item.expires_at
                          ? dateTime(
                              item.expires_at
                            )
                          : "Lifetime"}
                      </span>
                    </div>

                    <span
                      className={`pill ${
                        displayStatus === "active"
                          ? "online"
                          : "offline"
                      }`}
                    >
                      {displayStatus}
                    </span>
                  </div>
                );
              })}
            </div>

            <div
              className="botActions"
              style={{
                marginTop: "18px",
                justifyContent: "space-between",
              }}
            >
              <button
                className="secondaryButton smallButton"
                disabled={entPage <= 1}
                onClick={() =>
                  runAction(() =>
                    loadEntitlements(entPage - 1)
                  )
                }
              >
                Sebelumnya
              </button>

              <span className="muted">
                Halaman {entPage} /{" "}
                {entLastPage} · {entTotal} data
              </span>

              <button
                className="secondaryButton smallButton"
                disabled={
                  entPage >= entLastPage
                }
                onClick={() =>
                  runAction(() =>
                    loadEntitlements(entPage + 1)
                  )
                }
              >
                Berikutnya
              </button>
            </div>
          </>
        )}

        {tab === "links" && (
          <>
            <form
              className="adminForm"
              onSubmit={searchLinks}
            >
              <label>Cari Member Link</label>

              <input
                value={linkQuery}
                onChange={(e) =>
                  setLinkQuery(e.target.value)
                }
                placeholder="Username, group, transaction code..."
              />

              <label>Status</label>

              <select
                value={linkStatus}
                onChange={(e) =>
                  setLinkStatus(e.target.value)
                }
                style={controlStyle}
              >
                <option value="">
                  Semua status
                </option>
                <option value="Aktif">
                  Aktif
                </option>
                <option value="Dihapus">
                  Dihapus
                </option>
              </select>

              <label>User ID</label>

              <input
                type="number"
                value={linkUserId}
                onChange={(e) =>
                  setLinkUserId(e.target.value)
                }
                placeholder="Opsional"
              />

              <label>Package ID</label>

              <input
                type="number"
                value={linkPackageId}
                onChange={(e) =>
                  setLinkPackageId(e.target.value)
                }
                placeholder="Opsional"
              />

              <button>
                Terapkan Filter
              </button>
            </form>

            <div className="moduleList">
              {links.length === 0 && (
                <div className="moduleRow">
                  <span className="muted">
                    Member link tidak ditemukan.
                  </span>
                </div>
              )}

              {links.map((link) => (
                <div
                  className="moduleRow"
                  key={link.id}
                >
                  <div>
                    <strong>
                      {link.group_name ??
                        `Member Link #${link.id}`}
                    </strong>

                    <span>
                      User {link.user_id ?? "-"} ·
                      Package{" "}
                      {link.package_id ?? "-"}
                    </span>

                    <span>
                      {link.transaction_code ??
                        "Tanpa transaction code"}
                    </span>
                  </div>

                  <span
                    className={`pill ${
                      link.status === "Aktif"
                        ? "online"
                        : "offline"
                    }`}
                  >
                    {link.status ?? "unknown"}
                  </span>
                </div>
              ))}
            </div>

            <div
              className="botActions"
              style={{
                marginTop: "18px",
                justifyContent: "space-between",
              }}
            >
              <button
                className="secondaryButton smallButton"
                disabled={linkPage <= 1}
                onClick={() =>
                  runAction(() =>
                    loadLinks(linkPage - 1)
                  )
                }
              >
                Sebelumnya
              </button>

              <span className="muted">
                Halaman {linkPage} /{" "}
                {linkLastPage} · {linkTotal} data
              </span>

              <button
                className="secondaryButton smallButton"
                disabled={
                  linkPage >= linkLastPage
                }
                onClick={() =>
                  runAction(() =>
                    loadLinks(linkPage + 1)
                  )
                }
              >
                Berikutnya
              </button>
            </div>
          </>
        )}

        {tab === "claims" && (
          <>
            <form
              className="adminForm"
              onSubmit={searchClaims}
            >
              <label>Cari Manual Claim</label>

              <input
                value={claimQuery}
                onChange={(e) =>
                  setClaimQuery(e.target.value)
                }
                placeholder="Claim code, paket, transaction code..."
              />

              <label>Status</label>

              <select
                value={claimStatus}
                onChange={(e) =>
                  setClaimStatus(e.target.value)
                }
                style={controlStyle}
              >
                <option value="">
                  Semua status
                </option>
                <option value="pending">
                  Pending
                </option>
                <option value="processing">
                  Processing
                </option>
                <option value="completed">
                  Completed
                </option>
                <option value="cancelled">
                  Cancelled
                </option>
              </select>

              <button>
                Terapkan Filter
              </button>
            </form>

            <div className="moduleList">
              {claims.length === 0 && (
                <div className="moduleRow">
                  <span className="muted">
                    Manual claim tidak ditemukan.
                  </span>
                </div>
              )}

              {claims.map((claim) => (
                <div
                  className="moduleRow"
                  key={claim.claim_code}
                >
                  <div>
                    <strong>
                      {claim.claim_code}
                    </strong>

                    <span>
                      {claim.package_name_snapshot} ·{" "}
                      {rupiah(claim.amount)}
                    </span>

                    <span>
                      {dateTime(claim.created_at)}
                    </span>
                  </div>

                  <div className="botActions">
                    <span
                      className={`pill ${
                        claim.status ===
                        "completed"
                          ? "online"
                          : claim.status ===
                              "pending"
                            ? "degraded"
                            : "unknown"
                      }`}
                    >
                      {claim.status}
                    </span>

                    <Link
                      href={`/payment/manual-claims/${encodeURIComponent(
                        claim.claim_code
                      )}`}
                      className="secondaryButton smallButton"
                    >
                      Detail
                    </Link>
                  </div>
                </div>
              ))}
            </div>

            <div
              className="botActions"
              style={{
                marginTop: "18px",
                justifyContent: "space-between",
              }}
            >
              <button
                className="secondaryButton smallButton"
                disabled={claimPage <= 1}
                onClick={() =>
                  runAction(() =>
                    loadClaims(claimPage - 1)
                  )
                }
              >
                Sebelumnya
              </button>

              <span className="muted">
                Halaman {claimPage} /{" "}
                {claimLastPage} · {claimTotal} data
              </span>

              <button
                className="secondaryButton smallButton"
                disabled={
                  claimPage >= claimLastPage
                }
                onClick={() =>
                  runAction(() =>
                    loadClaims(claimPage + 1)
                  )
                }
              >
                Berikutnya
              </button>
            </div>
          </>
        )}
      </section>
    </AppShell>
  );
}