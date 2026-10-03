"use client";

import Link from "next/link";
import {
  FormEvent,
  useEffect,
  useState,
} from "react";
import { useRouter } from "next/navigation";

import { AdminContentLoading } from "@/components/admin-content-loading";
import { AppShell } from "@/components/app-shell";
import { Select } from "@/components/select";
import { AuthUser, getMe } from "@/lib/api";
import {
  RejoinPendingData,
  RejoinPendingDetail,
  RejoinPendingItem,
  approveRejoin,
  getRejoinAll,
  getRejoinDetail,
  getRejoinPendingList,
  rejectRejoin,
} from "@/lib/payment-rejoin";

function dateTime(value: string | null) {
  if (!value) return "-";

  return new Date(value).toLocaleString("id-ID");
}

function statusPill(status: string | null) {
  if (status === "pending") return "pending";
  if (status === "approved") return "approved";
  if (status === "rejected") return "rejected";

  return "neutral";
}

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
  const [ownerPassword, setOwnerPassword] = useState("");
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
    setOwnerPassword("");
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
    if (ownerPassword.length === 0) {
      setError("Password OWNER wajib diisi.");
      return;
    }
    setBusy("approve");
    try {
      const response = await approveRejoin(
        detail.user_id,
        ownerPassword
      );
      setSuccess(response.data.message);
      setApproveConfirm("");
      setOwnerPassword("");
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
    if (ownerPassword.length === 0) {
      setError("Password OWNER wajib diisi.");
      return;
    }
    setBusy("reject");
    try {
      const response = await rejectRejoin(
        detail.user_id,
        rejectReason.trim(),
        ownerPassword
      );
      setSuccess(response.data.message);
      setRejectReason("");
      setRejectConfirm("");
      setOwnerPassword("");
      const refreshed = await getRejoinDetail(detail.user_id);
      setDetail(refreshed.data);
      await loadList(statusFilter);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Reject gagal.");
    } finally {
      setBusy(null);
    }
  }

  function formatPackageList(data: RejoinPendingData): string {
    const ownerSelected = data.owner_selected_pkgs || [];
    const selected = data.selected_pkgs || [];
    const eligible = data.eligible_package_ids || [];

    if (ownerSelected.length > 0) {
      return `Owner: [${ownerSelected.join(", ")}]`;
    }
    if (selected.length > 0) {
      const source = data.request_source === "profile_entitlement" ? " (eligible: " + eligible.join(", ") + ")" : "";
      return `User: [${selected.join(", ")}]${source}`;
    }
    if (data.package_id) {
      return `Legacy: ${data.package_id}`;
    }
    return "-";
  }

  function formatPackageNames(detail: RejoinPendingDetail): string {
    if (detail.package_names && detail.package_names.length > 0) {
      return detail.package_names.join(", ");
    }
    if (detail.package_name) {
      return detail.package_name;
    }
    return `Package #${detail.data.package_id ?? "-"}`;
  }

  if (loading || !user) {
    return (
      <AppShell
        user={user}
        title="Rejoin Management"
        subtitle="OWNER only · canonical rejoin_pending + outbox worker"
      >
        <AdminContentLoading label="Rejoin Management" rows={4} />
      </AppShell>
    );
  }

  return (
    <AppShell
      user={user}
      title="Rejoin Management"
      subtitle="OWNER only · canonical rejoin_pending + outbox worker"
    >
      {error && <div className="errorBox" role="alert">{error}</div>}
      {success && <div className="successBox" role="status">{success}</div>}

      <section className="pageHeaderRow">
        <div>
          <p className="eyebrow">PAYMENT / REJOIN</p>
          <h1>Rejoin Management</h1>
          <p className="muted">
            Filter bawaan Pending. Approve dan reject sama-sama
            membutuhkan token konfirmasi.
          </p>
        </div>
      </section>

      <section className="card cardTable">
        <div className="tableToolbar">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">FILTER</p>
              <h2>Pending / History</h2>
            </div>

            <span className="panelMeta">{total} request</span>
          </div>

          <form className="toolbarForm" onSubmit={applyFilter}>
            <label className="toolbarField">
              <span>Status</span>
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
            </label>

            <button type="submit">Terapkan</button>
          </form>
        </div>
      </section>

      <section className="opsLayout">
        <section className="card cardTable">
          <div className="tableToolbar">
            <div className="panelHeading">
              <div>
                <p className="eyebrow">REQUESTS</p>
                <h2>Daftar Rejoin</h2>
              </div>
            </div>

            <span className="panelMeta">
              {items.length} dari {total}
            </span>
          </div>

          <div className="dataTableWrap">
            <table className="dataTable">
              <thead>
                <tr>
                  <th>User</th>
                  <th>Paket</th>
                  <th>Status</th>
                  <th>Alasan</th>
                  <th>Request Code</th>
                  <th>Aksi</th>
                </tr>
              </thead>

              <tbody>
                {items.length === 0 && (
                  <tr>
                    <td colSpan={6}>
                      <div className="emptyState">
                        <strong>Tidak ada request.</strong>
                        <span>
                          {statusFilter === "pending"
                            ? "Semua request rejoin sudah diproses."
                            : "Coba filter status lain."}
                        </span>
                      </div>
                    </td>
                  </tr>
                )}

                {items.map((item) => (
                  <tr
                    className={
                      item.data.status === "pending"
                        ? undefined
                        : "isQuiet"
                    }
                    key={item.user_id}
                  >
                    <td>
                      <strong>User {item.user_id}</strong>
                      <small>
                        {item.created_at
                          ? dateTime(item.created_at)
                          : "-"}
                      </small>
                    </td>

                    <td className="muted">
                      {formatPackageList(item.data)}
                    </td>

                    <td>
                      <span className={`pill tableBadge ${statusPill(item.data.status)}`}>
                        {item.data.status}
                      </span>
                    </td>

                    <td>
                      {item.data.reason ? (
                        <span className="cellClamp" title={item.data.reason}>
                          {item.data.reason}
                        </span>
                      ) : (
                        <span className="muted">-</span>
                      )}
                    </td>

                    <td className="mono muted">
                      {item.data.request_code ?? "-"}
                    </td>

                    <td>
                      <div className="botActions">
                        <button
                          className="secondaryButton smallButton"
                          disabled={busy === "load"}
                          onClick={() => openDetail(item.user_id)}
                          type="button"
                        >
                          {busy === "load" ? "Memuat..." : "Buka"}
                        </button>
                      </div>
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
              <p className="eyebrow">DETAIL</p>
              <h2>{detail ? `Rejoin User ${detail.user_id}` : "Rejoin Detail"}</h2>
            </div>
          </div>

          {!detail ? (
            <div className="emptyState">
              <strong>Pilih request dari daftar.</strong>
              <span>Detail paket, entitlement, dan blocker akan muncul di sini.</span>
            </div>
          ) : (
            <>
              <div className="moduleList">
                <div className="moduleRow">
                  <span>Package(s)</span>
                  <strong>{formatPackageNames(detail)}</strong>
                </div>
                <div className="moduleRow">
                  <span>Request Code</span>
                  <strong>{detail.data.request_code ?? "-"}</strong>
                </div>
                <div className="moduleRow">
                  <span>Source</span>
                  <strong>{detail.data.request_source ?? "proof"}</strong>
                </div>
                <div className="moduleRow">
                  <span>Status</span>
                  <span className={`pill tableBadge ${statusPill(detail.data.status)}`}>
                    {detail.data.status}
                  </span>
                </div>
                <div className="moduleRow">
                  <span>Selected by User</span>
                  <strong>
                    {detail.data.selected_pkgs.length > 0
                      ? detail.data.selected_pkgs.join(", ")
                      : "-"}
                  </strong>
                </div>
                <div className="moduleRow">
                  <span>Verified by Owner</span>
                  <strong>
                    {detail.data.owner_selected_pkgs.length > 0
                      ? detail.data.owner_selected_pkgs.join(", ")
                      : "-"}
                  </strong>
                </div>
                {detail.data.request_source === "profile_entitlement" && (
                  <div className="moduleRow">
                    <span>Eligible Packages</span>
                    <strong>
                      {detail.data.eligible_package_ids.length > 0
                        ? detail.data.eligible_package_ids.join(", ")
                        : "-"}
                    </strong>
                  </div>
                )}
                <div className="moduleRow">
                  <span>Entitlements</span>
                  <strong className="valueStack">
                    {Object.entries(detail.current_entitlement_statuses).map(
                      ([pkgId, status]) => {
                        const pkgIdNum = Number(pkgId);
                        return (
                          <span key={pkgId}>
                            #{pkgId}: {status ?? "none"} /{" "}
                            {detail.current_entitlement_active_map[pkgIdNum]
                              ? "active"
                              : "inactive"}
                          </span>
                        );
                      }
                    )}
                  </strong>
                </div>
                <div className="moduleRow">
                  <span>User Blocked</span>
                  <strong>
                    {detail.user_blocked ? "YES" : "NO"}
                  </strong>
                </div>
                <div className="moduleRow">
                  <span>Can Approve</span>
                  <span className={`pill tableBadge ${detail.can_approve ? "active" : "amber"}`}>
                    {detail.can_approve ? "YES" : "NO"}
                  </span>
                </div>
                <div className="moduleRow">
                  <span>Can Reject</span>
                  <span className={`pill tableBadge ${detail.can_reject ? "active" : "amber"}`}>
                    {detail.can_reject ? "YES" : "NO"}
                  </span>
                </div>
              </div>

              {detail.blockers.length > 0 && (
                <div className="noteBox danger">
                  <strong>Mengapa approve disabled:</strong>
                  <ul>
                    {detail.blockers.map((b) => (
                      <li key={b}>{b}</li>
                    ))}
                  </ul>
                </div>
              )}

              <form
                className="adminForm adminFormDense"
                onSubmit={submitApprove}
              >
                <label>Ketik APPROVE untuk konfirmasi</label>
                <input
                  className="confirmInput"
                  value={approveConfirm}
                  onChange={(e) => setApproveConfirm(e.target.value)}
                  placeholder="APPROVE"
                  autoComplete="off"
                />
                <label>Password OWNER saat ini</label>
                <input
                  type="password"
                  value={ownerPassword}
                  onChange={(e) => setOwnerPassword(e.target.value)}
                  autoComplete="current-password"
                />
                <button
                  disabled={
                    !detail.can_approve ||
                    busy !== null ||
                    approveConfirm !== "APPROVE" ||
                    ownerPassword.length === 0
                  }
                  type="submit"
                >
                  {busy === "approve" ? "Memproses..." : "Approve Rejoin"}
                </button>
              </form>

              <div className="botActions">
                <Link
                  href={`/admin/payment/users/${detail.user_id}`}
                  className="secondaryButton smallButton"
                >
                  Buka User Detail
                </Link>
                <Link
                  href={`/admin/payment/membership-management?user_id=${detail.user_id}`}
                  className="secondaryButton smallButton"
                >
                  Membership
                </Link>
              </div>

              {detail.can_reject && (
                <form
                  className="adminForm adminFormDense dangerZone"
                  onSubmit={submitReject}
                >
                  <label>Alasan Reject</label>
                  <input
                    value={rejectReason}
                    onChange={(e) => setRejectReason(e.target.value)}
                    placeholder="Minimal 3 karakter"
                  />
                  <label>Ketik REJECT untuk konfirmasi</label>
                  <input
                    className="confirmInput"
                    value={rejectConfirm}
                    onChange={(e) => setRejectConfirm(e.target.value)}
                    placeholder="REJECT"
                    autoComplete="off"
                  />
                  <label>Password OWNER saat ini</label>
                  <input
                    type="password"
                    value={ownerPassword}
                    onChange={(e) => setOwnerPassword(e.target.value)}
                    autoComplete="current-password"
                  />
                  <button
                    className="dangerButton"
                    disabled={
                      busy !== null ||
                      rejectConfirm !== "REJECT" ||
                      ownerPassword.length === 0
                    }
                    type="submit"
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