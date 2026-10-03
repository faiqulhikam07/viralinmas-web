"use client";

import Link from "next/link";
import {
  useEffect,
  useState,
} from "react";
import {
  useParams,
  useRouter,
} from "next/navigation";

import { AdminContentLoading } from "@/components/admin-content-loading";
import { AppShell } from "@/components/app-shell";
import {
  AuthUser,
  PaymentTransactionDetail,
  getMe,
  getPaymentTransaction,
} from "@/lib/api";
import {
  PaymentTransactionDecisionAction,
  PaymentTransactionDecisionReadiness,
  getPaymentTransactionDecisionReadiness,
  queuePaymentTransactionApprove,
  queuePaymentTransactionReject,
} from "@/lib/payment-transaction-decisions";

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

  return new Date(value).toLocaleString(
    "id-ID"
  );
}

function transactionStatusClass(status: string | null) {
  const value = (status ?? "").toLowerCase();
  if (
    ["success", "settled", "paid", "completed", "approved", "active"].includes(
      value
    )
  ) {
    return "completed";
  }
  if (
    [
      "pending",
      "processing",
      "awaiting",
      "initiated",
      "queued",
      "draft",
      "planned",
    ].includes(value)
  ) {
    return "pending";
  }
  if (
    [
      "failed",
      "rejected",
      "cancelled",
      "canceled",
      "expired",
      "error",
      "blocked",
    ].includes(value)
  ) {
    return "cancelled";
  }
  return "neutral";
}

export default function TransactionDetailPage() {
  const params = useParams();
  const router = useRouter();

  const [user, setUser] =
    useState<AuthUser | null>(null);

  const [transaction, setTransaction] =
    useState<PaymentTransactionDetail | null>(
      null
    );

  const [error, setError] = useState("");
  const [decisionReadiness, setDecisionReadiness] =
    useState<PaymentTransactionDecisionReadiness | null>(null);
  const [decisionAction, setDecisionAction] =
    useState<PaymentTransactionDecisionAction | null>(null);
  const [decisionError, setDecisionError] = useState("");
  const [decisionBusy, setDecisionBusy] = useState(false);
  const [approveConfirmation, setApproveConfirmation] = useState("");
  const [rejectConfirmation, setRejectConfirmation] = useState("");
  const [rejectReason, setRejectReason] = useState("");
  const [ownerPassword, setOwnerPassword] = useState("");

  const transactionId = Number(params.id);

  useEffect(() => {
    if (
      !Number.isInteger(transactionId)
    ) {
      router.replace("/admin/payment");
      return;
    }

    Promise.all([
      getMe(),
      getPaymentTransaction(
        transactionId
      ),
      getPaymentTransactionDecisionReadiness(
        transactionId
      ),
    ])
      .then(([me, data, readiness]) => {
        setUser(me.data);
        setTransaction(data.data);
        setDecisionReadiness(readiness.data);
      })
      .catch((e) => {
        if (e instanceof Error) {
          setError(e.message);
        }
      });
  }, [router, transactionId]);

  async function refreshDecisionReadiness() {
    const readiness =
      await getPaymentTransactionDecisionReadiness(
        transactionId
      );
    setDecisionReadiness(readiness.data);
  }

  async function queueApprove() {
    if (approveConfirmation !== "APPROVE") {
      setDecisionError(
        'Ketik "APPROVE" untuk konfirmasi.'
      );
      return;
    }

    if (ownerPassword.length === 0) {
      setDecisionError(
        "Password OWNER wajib diisi."
      );
      return;
    }

    setDecisionBusy(true);
    setDecisionError("");

    try {
      const response =
        await queuePaymentTransactionApprove(
          transactionId,
          ownerPassword
        );
      setDecisionAction(response.data);
      await refreshDecisionReadiness();
    } catch (e) {
      setDecisionError(
        e instanceof Error
          ? e.message
          : "Gagal mengantrikan approval."
      );
    } finally {
      setOwnerPassword("");
      setDecisionBusy(false);
    }
  }

  async function queueReject() {
    if (rejectConfirmation !== "REJECT") {
      setDecisionError(
        'Ketik "REJECT" untuk konfirmasi.'
      );
      return;
    }

    if (rejectReason.trim().length < 3) {
      setDecisionError(
        "Alasan reject minimal 3 karakter."
      );
      return;
    }

    if (ownerPassword.length === 0) {
      setDecisionError(
        "Password OWNER wajib diisi."
      );
      return;
    }

    setDecisionBusy(true);
    setDecisionError("");

    try {
      const response =
        await queuePaymentTransactionReject(
          transactionId,
          rejectReason.trim(),
          ownerPassword
        );
      setDecisionAction(response.data);
      await refreshDecisionReadiness();
    } catch (e) {
      setDecisionError(
        e instanceof Error
          ? e.message
          : "Gagal mengantrikan rejection."
      );
    } finally {
      setOwnerPassword("");
      setDecisionBusy(false);
    }
  }

  if (!user || !transaction) {
    return (
      <AppShell
        user={user}
        title="Transaction Detail"
        subtitle={
          transaction
            ? (transaction.transaction_code ??
              `Transaction #${transaction.id}`)
            : `Transaction #${transactionId}`
        }
      >
        {error && (
          <div className="errorBox" role="alert">
            {error}
          </div>
        )}
        <AdminContentLoading label="Transaction Detail" rows={4} />
      </AppShell>
    );
  }

  return (
    <AppShell
      user={user}
      title="Transaction Detail"
      subtitle={
        transaction.transaction_code ??
        `Transaction #${transaction.id}`
      }
    >
      {error && (
        <div className="errorBox" role="alert">
          {error}
        </div>
      )}

      <section className="pageHeaderRow">
        <div>
          <p className="eyebrow">PAYMENT / TRANSACTION</p>
          <h1 className="mono">
            {transaction.transaction_code ?? `#${transaction.id}`}
          </h1>
          <p className="muted">
            {transaction.status ?? "-"} · {rupiah(transaction.harga_bayar)}
          </p>
        </div>
      </section>

      <section className="inlineStats">
        <div className="inlineStat">
          <span>Status</span>
          <strong>{transaction.status ?? "-"}</strong>
        </div>
        <div className="inlineStat isSuccess">
          <span>Nominal</span>
          <strong>{rupiah(transaction.harga_bayar)}</strong>
        </div>
        <div className="inlineStat">
          <span>Source</span>
          <strong>{transaction.source ?? "-"}</strong>
        </div>
        <div className="inlineStat">
          <span>Created</span>
          <strong>{dateTime(transaction.created_at)}</strong>
        </div>
      </section>

      <section className="opsSplit">
        <section className="card cardDense">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">TRANSACTION</p>
              <h2>Informasi Transaksi</h2>
            </div>
            <span
              className={`pill tableBadge ${transactionStatusClass(transaction.status)}`}
            >
              {transaction.status ?? "-"}
            </span>
          </div>

          <div className="moduleList">
            <div className="moduleRow">
              <span>ID</span>
              <strong className="mono">{transaction.id}</strong>
            </div>

            <div className="moduleRow">
              <span>Transaction Code</span>
              <strong className="mono">
                {transaction.transaction_code ?? "-"}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Status</span>
              <span
                className={`pill tableBadge ${transactionStatusClass(transaction.status)}`}
              >
                {transaction.status ?? "-"}
              </span>
            </div>

            <div className="moduleRow">
              <span>Nominal</span>
              <strong className="mono">
                {rupiah(transaction.harga_bayar)}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Source</span>
              <strong>{transaction.source ?? "-"}</strong>
            </div>

            <div className="moduleRow">
              <span>Created</span>
              <strong>{dateTime(transaction.created_at)}</strong>
            </div>
          </div>
        </section>

        <section className="card cardDense">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">CUSTOMER</p>
              <h2>User &amp; Paket</h2>
            </div>
          </div>

          <div className="moduleList">
            <div className="moduleRow">
              <span>User ID</span>

              {transaction.user_id ? (
                <Link
                  href={`/admin/payment/users/${transaction.user_id}`}
                  className="secondaryButton smallButton mono"
                >
                  {transaction.user_id}
                </Link>
              ) : (
                <strong>-</strong>
              )}
            </div>

            <div className="moduleRow">
              <span>Package Type</span>
              <strong>{transaction.package_type ?? "-"}</strong>
            </div>

            <div className="moduleRow">
              <span>Package Label</span>
              <strong>{transaction.package_label ?? "-"}</strong>
            </div>

            <div className="moduleRow">
              <span>Promo</span>
              <strong>{transaction.promo_used ?? "-"}</strong>
            </div>

            <div className="moduleRow">
              <span>Created By</span>
              <strong>{transaction.created_by ?? "-"}</strong>
            </div>
          </div>
        </section>
      </section>

      <section className="card cardTable">
        <div className="tableToolbar">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">TRANSACTION ITEMS</p>
              <h2>Snapshot Paket</h2>
            </div>
            <span className="panelMeta">
              {transaction.items.length} item
            </span>
          </div>
        </div>

        <div className="dataTableWrap">
          <table className="dataTable">
            <thead>
              <tr>
                <th>Package ID</th>
                <th>Package Name</th>
                <th data-align="right">Harga Snapshot</th>
              </tr>
            </thead>

            <tbody>
              {transaction.items.length === 0 && (
                <tr>
                  <td colSpan={3}>
                    <div className="emptyState">
                      <strong>Tidak ada transaction_items.</strong>
                      <span>
                        Transaksi ini belum memiliki snapshot paket.
                      </span>
                    </div>
                  </td>
                </tr>
              )}

              {transaction.items.map((item) => (
                <tr key={item.id}>
                  <td className="mono muted">{item.package_id}</td>
                  <td>
                    <strong>{item.package_name_snapshot}</strong>
                  </td>
                  <td data-align="right" className="mono">
                    {rupiah(item.package_price_snapshot)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="card cardDense">
        <div className="panelHeading">
          <div>
            <p className="eyebrow">OWNER DECISION</p>
            <h2>Approve / Reject dari Web</h2>
          </div>
        </div>

        <div className="noteBox info">
          Keputusan diproses melalui <strong>transaction worker</strong>. Di
          development, live execution tetap terkunci sehingga action hanya masuk
          antrean untuk inspeksi. Production membutuhkan gate Telegram dan
          transaction execution yang eksplisit sebelum worker boleh mengubah
          transaksi atau menghubungi Telegram.
        </div>

        {decisionError && (
          <div className="errorBox" role="alert">
            {decisionError}
          </div>
        )}

        {decisionAction && (
          <div className="noteBox success">
            <strong>Action berhasil diantrekan</strong>
            {decisionAction.decision} · {decisionAction.action_status}
            <div className="botActions">
              <Link
                className="secondaryButton smallButton"
                href={`/admin/telegram-actions/${decisionAction.action_id}`}
              >
                Action #{decisionAction.action_id}
              </Link>
            </div>
          </div>
        )}

        {decisionReadiness?.active_action_id && !decisionAction && (
          <div className="noteBox info">
            <strong>Decision action sudah ada</strong>
            {decisionReadiness.active_action_decision} ·{" "}
            {decisionReadiness.active_action_status}
            <div className="botActions">
              <Link
                className="secondaryButton smallButton"
                href={`/admin/telegram-actions/${decisionReadiness.active_action_id}`}
              >
                Action #{decisionReadiness.active_action_id}
              </Link>
            </div>
          </div>
        )}

        {user.role !== "OWNER" ? (
          <p className="muted">
            ADMIN hanya dapat melihat transaksi. Approve/reject web khusus OWNER.
          </p>
        ) : (
          <>
            <section className="adminForm adminFormDense">
              <label htmlFor="owner-password">
                Password OWNER saat ini
              </label>
              <input
                id="owner-password"
                type="password"
                value={ownerPassword}
                onChange={(event) => setOwnerPassword(event.target.value)}
                autoComplete="current-password"
                disabled={decisionBusy}
              />
            </section>

            <section className="opsSplit">
              <form
                className="adminForm adminFormDense"
                onSubmit={(event) => {
                  event.preventDefault();
                  void queueApprove();
                }}
              >
                <h3>Approve</h3>
                {decisionReadiness?.approve_blockers.map((blocker) => (
                  <p className="errorText" key={blocker}>
                    {blocker}
                  </p>
                ))}
                <label htmlFor="approve-confirmation">Konfirmasi</label>
                <input
                  id="approve-confirmation"
                  className="confirmInput"
                  value={approveConfirmation}
                  onChange={(event) => setApproveConfirmation(event.target.value)}
                  placeholder='Ketik "APPROVE"'
                  autoComplete="off"
                  disabled={decisionBusy || !decisionReadiness?.can_approve}
                />
                <button
                  type="submit"
                  disabled={
                    decisionBusy ||
                    !decisionReadiness?.can_approve ||
                    approveConfirmation !== "APPROVE" ||
                    ownerPassword.length === 0
                  }
                >
                  {decisionBusy ? "Memproses..." : "Queue Approve"}
                </button>
              </form>

              <form
                className="adminForm adminFormDense dangerZone"
                onSubmit={(event) => {
                  event.preventDefault();
                  void queueReject();
                }}
              >
                <h3>Reject</h3>
                {decisionReadiness?.reject_blockers.map((blocker) => (
                  <p className="errorText" key={blocker}>
                    {blocker}
                  </p>
                ))}
                <label htmlFor="reject-reason">Alasan</label>
                <textarea
                  id="reject-reason"
                  value={rejectReason}
                  onChange={(event) => setRejectReason(event.target.value)}
                  placeholder="Alasan pembayaran ditolak"
                  disabled={decisionBusy || !decisionReadiness?.can_reject}
                />
                <label htmlFor="reject-confirmation">Konfirmasi</label>
                <input
                  id="reject-confirmation"
                  className="confirmInput"
                  value={rejectConfirmation}
                  onChange={(event) => setRejectConfirmation(event.target.value)}
                  placeholder='Ketik "REJECT"'
                  autoComplete="off"
                  disabled={decisionBusy || !decisionReadiness?.can_reject}
                />
                <button
                  type="submit"
                  className="dangerButton"
                  disabled={
                    decisionBusy ||
                    !decisionReadiness?.can_reject ||
                    rejectConfirmation !== "REJECT" ||
                    rejectReason.trim().length < 3 ||
                    ownerPassword.length === 0
                  }
                >
                  {decisionBusy ? "Memproses..." : "Queue Reject"}
                </button>
              </form>
            </section>
          </>
        )}
      </section>

      <div className="botActions">
        <Link
          href="/admin/payment"
          className="secondaryButton"
        >
          Kembali ke Payment
        </Link>
      </div>
    </AppShell>
  );
}
