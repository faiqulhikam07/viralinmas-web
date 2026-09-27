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

    setDecisionBusy(true);
    setDecisionError("");

    try {
      const response =
        await queuePaymentTransactionApprove(
          transactionId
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

    setDecisionBusy(true);
    setDecisionError("");

    try {
      const response =
        await queuePaymentTransactionReject(
          transactionId,
          rejectReason.trim()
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
          <div className="errorBox">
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
      <section className="grid">
        <section className="card">
          <p className="eyebrow">
            TRANSACTION
          </p>

          <h2>Informasi Transaksi</h2>

          <div className="moduleList">
            <div className="moduleRow">
              <span>ID</span>
              <strong>
                {transaction.id}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Transaction Code</span>
              <strong>
                {transaction.transaction_code ??
                  "-"}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Status</span>
              <strong>
                {transaction.status ??
                  "-"}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Nominal</span>
              <strong>
                {rupiah(
                  transaction.harga_bayar
                )}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Source</span>
              <strong>
                {transaction.source ??
                  "-"}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Created</span>
              <strong>
                {dateTime(
                  transaction.created_at
                )}
              </strong>
            </div>
          </div>
        </section>

        <section className="card">
          <p className="eyebrow">
            CUSTOMER
          </p>

          <h2>User & Paket</h2>

          <div className="moduleList">
            <div className="moduleRow">
              <span>User ID</span>

              {transaction.user_id ? (
                <Link
                  href={`/admin/payment/users/${transaction.user_id}`}
                  className="secondaryButton smallButton"
                >
                  {transaction.user_id}
                </Link>
              ) : (
                <strong>-</strong>
              )}
            </div>

            <div className="moduleRow">
              <span>Package Type</span>
              <strong>
                {transaction.package_type ??
                  "-"}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Package Label</span>
              <strong>
                {transaction.package_label ??
                  "-"}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Promo</span>
              <strong>
                {transaction.promo_used ??
                  "-"}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Created By</span>
              <strong>
                {transaction.created_by ??
                  "-"}
              </strong>
            </div>
          </div>
        </section>
      </section>

      <section className="card dashboardSection">
        <p className="eyebrow">
          TRANSACTION ITEMS
        </p>

        <h2>Snapshot Paket</h2>

        <div className="moduleList">
          {transaction.items.length ===
            0 && (
            <div className="moduleRow">
              <span className="muted">
                Tidak ada transaction_items.
              </span>
            </div>
          )}

          {transaction.items.map(
            (item) => (
              <div
                className="moduleRow"
                key={item.id}
              >
                <div>
                  <strong>
                    {
                      item.package_name_snapshot
                    }
                  </strong>

                  <span>
                    Package ID{" "}
                    {item.package_id}
                  </span>

                  <span>
                    Snapshot{" "}
                    {rupiah(
                      item.package_price_snapshot
                    )}
                  </span>
                </div>
              </div>
            )
          )}
        </div>
      </section>

      <section className="card dashboardSection">
        <p className="eyebrow">
          OWNER DECISION
        </p>

        <h2>Approve / Reject dari Web</h2>

        <p className="muted">
          Keputusan diproses melalui <strong>transaction worker</strong>. Di development,
          live execution tetap terkunci sehingga action hanya masuk antrean untuk
          inspeksi. Production membutuhkan gate Telegram dan transaction execution
          yang eksplisit sebelum worker boleh mengubah transaksi atau menghubungi Telegram.
        </p>

        {decisionError && (
          <div className="errorBox">
            {decisionError}
          </div>
        )}

        {decisionAction && (
          <div className="moduleRow">
            <div>
              <strong>Action berhasil diantrikan</strong>
              <span>
                {decisionAction.decision} · {decisionAction.action_status}
              </span>
            </div>
            <Link
              className="secondaryButton smallButton"
              href={`/admin/telegram-actions/${decisionAction.action_id}`}
            >
              Action #{decisionAction.action_id}
            </Link>
          </div>
        )}

        {decisionReadiness?.active_action_id && !decisionAction && (
          <div className="moduleRow">
            <div>
              <strong>Decision action sudah ada</strong>
              <span>
                {decisionReadiness.active_action_decision} · {decisionReadiness.active_action_status}
              </span>
            </div>
            <Link
              className="secondaryButton smallButton"
              href={`/admin/telegram-actions/${decisionReadiness.active_action_id}`}
            >
              Action #{decisionReadiness.active_action_id}
            </Link>
          </div>
        )}

        {user.role !== "OWNER" ? (
          <p className="muted">
            ADMIN hanya dapat melihat transaksi. Approve/reject web khusus OWNER.
          </p>
        ) : (
          <section className="grid" style={{ marginTop: "16px" }}>
            <form
              className="adminForm"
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
                value={approveConfirmation}
                onChange={(event) => setApproveConfirmation(event.target.value)}
                placeholder='Ketik "APPROVE"'
                disabled={decisionBusy || !decisionReadiness?.can_approve}
              />
              <button
                type="submit"
                disabled={
                  decisionBusy ||
                  !decisionReadiness?.can_approve ||
                  approveConfirmation !== "APPROVE"
                }
              >
                {decisionBusy ? "Memproses..." : "Queue Approve"}
              </button>
            </form>

            <form
              className="adminForm"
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
                value={rejectConfirmation}
                onChange={(event) => setRejectConfirmation(event.target.value)}
                placeholder='Ketik "REJECT"'
                disabled={decisionBusy || !decisionReadiness?.can_reject}
              />
              <button
                type="submit"
                disabled={
                  decisionBusy ||
                  !decisionReadiness?.can_reject ||
                  rejectConfirmation !== "REJECT" ||
                  rejectReason.trim().length < 3
                }
              >
                {decisionBusy ? "Memproses..." : "Queue Reject"}
              </button>
            </form>
          </section>
        )}
      </section>

      <div style={{ marginTop: "20px" }}>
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