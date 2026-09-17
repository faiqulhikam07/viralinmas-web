"use client";

import Link from "next/link";
import {
  FormEvent,
  useEffect,
  useState,
} from "react";
import { useRouter } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import { Select } from "@/components/select";
import { AuthUser, getMe } from "@/lib/api";
import {
  RejoinPendingDetail,
  RejoinPendingItem,
  approveRejoin,
  getRejoinAll,
  getRejoinDetail,
  getRejoinPendingList,
  rejectRejoin,
} from "@/lib/payment-rejoin";

export default function RejoinManagementPage() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [items, setItems] = useState<RejoinPendingItem[]>([]);
  const [total, setTotal] = useState(0);
  const [statusFilter, setStatusFilter] = useState("pending");
  const [detail, setDetail] = useState<RejoinPendingDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<"approve" | "reject" | "load" | null>(null);
  const [approveConfirm, setApproveConfirm] = useState("");
  const [rejectReason, setRejectReason] = useState("");
  const [rejectConfirm, setRejectConfirm] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  async function loadList(status: string) {
    const response =
      status === "pending"
        ? await getRejoinPendingList()
        : await getRejoinAll(status || undefined);
    setItems(response.data.items);
    setTotal(response.data.total);
  }

  useEffect(() => {
    getMe()
      .then(async (me) => {
        if (me.data.role !== "OWNER") {
          router.replace("/admin/payment");
          return;
        }
        setUser(me.data);
        await loadList("pending");
      })
      .catch(() => router.replace("/login"))
      .finally(() => setLoading(false));
  }, [router]);

  async function applyFilter(e?: FormEvent) {
    e?.preventDefault();
    setError("");
    try {
      await loadList(statusFilter);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Gagal memuat rejoin.");
    }
  }

  async function openDetail(userId: number) {
    setError("");
    setSuccess("");
    setDetail(null);
    setApproveConfirm("");
    setRejectReason("");
    setRejectConfirm("");
    setBusy("load");
    try {
      const response = await getRejoinDetail(userId);
      setDetail(response.data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Gagal membuka detail.");
    } finally {
      setBusy(null);
    }
  }

  async function submitApprove(e: FormEvent) {
    e.preventDefault();
    if (!detail) return;
    if (busy !== null) return;
    setError("");
    setSuccess("");
    if (approveConfirm !== "APPROVE") {
      setError('Ketik "APPROVE" untuk konfirmasi.');
      return;
    }
    setBusy("approve");
    try {
      const response = await approveRejoin(detail.user_id);
      setSuccess(response.data.message);
      setApproveConfirm("");
      const refreshed = await getRejoinDetail(detail.user_id);
      setDetail(refreshed.data);
      await loadList(statusFilter);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Approve gagal.");
    } finally {
      setBusy(null);
    }
  }

  async function submitReject(e: FormEvent) {
    e.preventDefault();
    if (!detail) return;
    setError("");
    setSuccess("");
    if (rejectConfirm !== "REJECT") {
      setError('Ketik "REJECT" untuk konfirmasi.');
      return;
    }
    if (rejectReason.trim().length < 3) {
      setError("Alasan reject minimal 3 karakter.");
      return;
    }
    setBusy("reject");
    try {
      const response = await rejectRejoin(
        detail.user_id,
        rejectReason.trim()
      );
      setSuccess(response.data.message);
      setRejectReason("");
      setRejectConfirm("");
      const refreshed = await getRejoinDetail(detail.user_id);
      setDetail(refreshed.data);
      await loadList(statusFilter);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Reject gagal.");
    } finally {
      setBusy(null);
    }
  }

  if (loading || !user) {
    return <main className="loadingPage">Memuat Rejoin Management...</main>;
  }

  return (
    <AppShell
      user={user}
      title="Rejoin Management"
      subtitle="OWNER only · canonical rejoin_pending + outbox worker"
    >
      {error && <div className="errorBox">{error}</div>}
      {success && (
        <div
          style={{
            marginBottom: "18px",
            padding: "12px 14px",
            border: "1px solid #bbf7d0",
            borderRadius: "10px",
            background: "#f0fdf4",
            color: "#166534",
            fontSize: "13px",
          }}
        >
          {success}
        </div>
      )}

      <section className="card dashboardSection">
        <p className="eyebrow">FILTER</p>
        <h2>Pending / History</h2>
        <form className="adminForm" onSubmit={applyFilter}>
          <label>Status</label>
          <Select
            value={statusFilter}
            onChange={setStatusFilter}
            options={[
              { value: "pending", label: "Pending" },
              { value: "", label: "Semua" },
              { value: "approved", label: "Approved" },
              { value: "rejected", label: "Rejected" },
            ]}
          />
          <button>Terapkan</button>
        </form>
        <p className="muted" style={{ marginTop: "10px" }}>
          Total: {total}
        </p>
      </section>

      <section className="grid">
        <section className="card">
          <p className="eyebrow">REQUESTS</p>
          <h2>Daftar Rejoin</h2>
          <div className="moduleList">
            {items.length === 0 && (
              <div className="moduleRow">
                <span className="muted">Tidak ada request.</span>
              </div>
            )}
            {items.map((item) => (
              <div className="moduleRow" key={item.user_id}>
                <div>
                  <strong>User {item.user_id}</strong>
                  <span>
                    Package #{item.data.package_id ?? "-"} ·{" "}
                    {item.data.status}
                  </span>
                  <span>{item.data.reason ?? "-"}</span>
                </div>
                <button
                  className="secondaryButton smallButton"
                  disabled={busy === "load"}
                  onClick={() => openDetail(item.user_id)}
                >
                  Buka
                </button>
              </div>
            ))}
          </div>
        </section>

        <section className="card">
          <p className="eyebrow">DETAIL</p>
          <h2>Rejoin Detail</h2>
          {!detail ? (
            <p className="muted">Pilih request dari daftar.</p>
          ) : (
            <>
              <div className="moduleList">
                <div className="moduleRow">
                  <span>User</span>
                  <strong>{detail.user_id}</strong>
                </div>
                <div className="moduleRow">
                  <span>Package</span>
                  <strong>
                    {detail.package_name ??
                      `Package #${detail.data.package_id}`}
                  </strong>
                </div>
                <div className="moduleRow">
                  <span>Entitlement</span>
                  <strong>
                    {detail.current_entitlement_status ?? "-"} /{" "}
                    {detail.current_entitlement_active ? "active" : "inactive"}
                  </strong>
                </div>
                <div className="moduleRow">
                  <span>Blocked</span>
                  <strong>{detail.user_blocked ? "YES" : "NO"}</strong>
                </div>
                <div className="moduleRow">
                  <span>Can approve</span>
                  <strong>{detail.can_approve ? "YES" : "NO"}</strong>
                </div>
                <div className="moduleRow">
                  <span>Can reject</span>
                  <strong>{detail.can_reject ? "YES" : "NO"}</strong>
                </div>
              </div>

              {detail.blockers.length > 0 && (
                <div
                  style={{
                    marginTop: "12px",
                    padding: "12px 14px",
                    border: "1px solid #fecaca",
                    borderRadius: "10px",
                    background: "#fef2f2",
                    fontSize: "13px",
                  }}
                >
                  <strong>Mengapa approve disabled:</strong>
                  <ul style={{ margin: "8px 0 0", paddingLeft: "18px" }}>
                    {detail.blockers.map((b) => (
                      <li key={b}>{b}</li>
                    ))}
                  </ul>
                </div>
              )}

              <form
                className="adminForm"
                onSubmit={submitApprove}
                style={{ marginTop: "14px" }}
              >
                <label>Ketik APPROVE untuk konfirmasi</label>
                <input
                  value={approveConfirm}
                  onChange={(e) => setApproveConfirm(e.target.value)}
                  placeholder="APPROVE"
                  autoComplete="off"
                />
                <button
                  disabled={
                    !detail.can_approve ||
                    busy !== null ||
                    approveConfirm !== "APPROVE"
                  }
                >
                  {busy === "approve" ? "Memproses..." : "Approve Rejoin"}
                </button>
              </form>
              <div
                style={{
                  display: "flex",
                  gap: "10px",
                  marginTop: "14px",
                  flexWrap: "wrap",
                }}
              >
                <Link
                  href={`/admin/payment/users/${detail.user_id}`}
                  className="secondaryButton"
                >
                  Buka User Detail
                </Link>
                <Link
                  href={`/admin/payment/membership-management?user_id=${detail.user_id}`}
                  className="secondaryButton"
                >
                  Membership
                </Link>
              </div>

              {detail.can_reject && (
                <form
                  className="adminForm"
                  onSubmit={submitReject}
                  style={{ marginTop: "14px" }}
                >
                  <label>Alasan Reject</label>
                  <input
                    value={rejectReason}
                    onChange={(e) => setRejectReason(e.target.value)}
                    placeholder="Minimal 3 karakter"
                  />
                  <label>Ketik REJECT untuk konfirmasi</label>
                  <input
                    value={rejectConfirm}
                    onChange={(e) => setRejectConfirm(e.target.value)}
                    placeholder="REJECT"
                    autoComplete="off"
                  />
                  <button
                    disabled={busy !== null || rejectConfirm !== "REJECT"}
                    className="secondaryButton"
                  >
                    {busy === "reject" ? "Memproses..." : "Reject Rejoin"}
                  </button>
                </form>
              )}
            </>
          )}
        </section>
      </section>
    </AppShell>
  );
}
