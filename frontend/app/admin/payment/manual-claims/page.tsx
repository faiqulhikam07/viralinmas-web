"use client";

import Link from "next/link";
import {
  FormEvent,
  useEffect,
  useRef,
  useState,
} from "react";
import { useRouter } from "next/navigation";

import { AdminContentLoading } from "@/components/admin-content-loading";
import { AppShell } from "@/components/app-shell";
import { Select } from "@/components/select";
import {
  AuthUser,
  ManualClaim,
  VipPackage,
  getMe,
  getPaymentManualClaims,
  getPaymentPackages,
} from "@/lib/api";
import {
  ManualClaimCreateResult,
  ManualClaimRedeemResult,
  createManualClaim,
  newRequestId,
  redeemManualClaim,
} from "@/lib/payment-manual-operations";

function rupiah(value: number) {
  return new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency: "IDR",
    maximumFractionDigits: 0,
  }).format(value);
}

function claimStatusClass(status: string) {
  if (status === "completed") return "completed";
  if (status === "pending") return "pending";
  if (status === "processing") return "processing";
  if (status === "cancelled") return "cancelled";
  return "neutral";
}

function claimIsQuiet(status: string) {
  return status === "completed" || status === "cancelled";
}

export default function ManualClaimsPage() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [packages, setPackages] = useState<VipPackage[]>([]);
  const [claims, setClaims] = useState<ManualClaim[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");
  const [pkgId, setPkgId] = useState("");
  const [amount, setAmount] = useState("");
  const [note, setNote] = useState("");
  const [ownerPassword, setOwnerPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [created, setCreated] = useState<ManualClaimCreateResult | null>(null);
  const [redeemCode, setRedeemCode] = useState("");
  const [redeemUser, setRedeemUser] = useState("");
  const [redeemConfirm, setRedeemConfirm] = useState("");
  const [redeemBusy, setRedeemBusy] = useState(false);
  const [redeemed, setRedeemed] = useState<ManualClaimRedeemResult | null>(
    null
  );
  const stableCreateRef = useRef<{ key: string; id: string } | null>(null);
  const stableRedeemRef = useRef<{ key: string; id: string } | null>(null);

  async function loadClaims() {
    const response = await getPaymentManualClaims({
      page: 1,
      limit: 50,
      status: statusFilter || undefined,
      q: search || undefined,
    });
    setClaims(response.data);
  }

  useEffect(() => {
    getMe()
      .then(async (me) => {
        if (me.data.role !== "OWNER") {
          router.replace("/admin/payment");
          return;
        }
        setUser(me.data);
        const [pkgs] = await Promise.all([
          getPaymentPackages(),
          loadClaims(),
        ]);
        setPackages(pkgs.data);
      })
      .catch(() => router.replace("/login"))
      .finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [router]);

  async function applyFilter(e?: FormEvent) {
    e?.preventDefault();
    setError("");
    try {
      await loadClaims();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Gagal memuat claims.");
    }
  }

  async function submitCreate(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setError("");
    setSuccess("");
    setCreated(null);
    const pid = Number(pkgId);
    const amt = Number(amount);
    if (!Number.isInteger(pid) || pid <= 0) {
      setError("Pilih package dari daftar.");
      return;
    }
    if (!Number.isInteger(amt) || amt < 0) {
      setError("Amount harus angka 0 atau lebih.");
      return;
    }
    if (ownerPassword.length === 0) {
      setError("Password OWNER wajib diisi.");
      return;
    }
    const cleanNote = note.trim() || null;
    const payloadKey = JSON.stringify({
      package_id: pid,
      amount: amt,
      customer_note: cleanNote,
    });
    if (!stableCreateRef.current || stableCreateRef.current.key !== payloadKey) {
      stableCreateRef.current = {
        key: payloadKey,
        id: newRequestId("manual-claim"),
      };
    }
    const requestId = stableCreateRef.current.id;
    setBusy(true);
    try {
      const response = await createManualClaim({
        request_id: requestId,
        package_id: pid,
        amount: amt,
        customer_note: cleanNote,
        owner_password: ownerPassword,
      });
      stableCreateRef.current = null;
      setCreated(response.data);
      setSuccess(
        response.data.replayed
          ? "Claim sudah ada (replay)."
          : `Claim ${response.data.claim.claim_code} dibuat.`
      );
      await loadClaims();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Gagal membuat claim.");
    } finally {
      setOwnerPassword("");
      setBusy(false);
    }
  }

  async function submitRedeem(e: FormEvent) {
    e.preventDefault();
    if (redeemBusy) return;
    setError("");
    setSuccess("");
    setRedeemed(null);
    const code = redeemCode.trim().toUpperCase();
    const uid = Number(redeemUser);
    if (!code) {
      setError("Claim code wajib diisi.");
      return;
    }
    if (!Number.isInteger(uid) || uid <= 0) {
      setError("Redeem User ID harus angka valid.");
      return;
    }
    if (redeemConfirm !== "REDEEM") {
      setError('Ketik "REDEEM" untuk konfirmasi.');
      return;
    }
    if (ownerPassword.length === 0) {
      setError("Password OWNER wajib diisi.");
      return;
    }
    const payloadKey = JSON.stringify({ claim_code: code, user_id: uid });
    if (!stableRedeemRef.current || stableRedeemRef.current.key !== payloadKey) {
      stableRedeemRef.current = {
        key: payloadKey,
        id: newRequestId("manual-redeem"),
      };
    }
    const requestId = stableRedeemRef.current.id;
    setRedeemBusy(true);
    try {
      const response = await redeemManualClaim(code, {
        request_id: requestId,
        user_id: uid,
        owner_password: ownerPassword,
      });
      stableRedeemRef.current = null;
      setRedeemed(response.data);
      setSuccess(
        response.data.replayed
          ? "Redeem replay: operasi yang sama sudah ada."
          : `Claim ${code} berhasil diredeem.`
      );
      await loadClaims();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Redeem gagal.");
    } finally {
      setOwnerPassword("");
      setRedeemBusy(false);
    }
  }

  if (loading || !user) {
    return (
      <AppShell
        user={user}
        title="Manual Claims"
        subtitle="OWNER only · lifecycle backend canonical"
      >
        <AdminContentLoading label="Manual Claims" rows={4} />
      </AppShell>
    );
  }

  const pendingCount = claims.filter((c) => c.status === "pending").length;
  const processingCount = claims.filter((c) => c.status === "processing").length;
  const completedCount = claims.filter((c) => c.status === "completed").length;

  return (
    <AppShell
      user={user}
      title="Manual Claims"
      subtitle="OWNER only · lifecycle backend canonical"
    >
      {error && (
        <div className="errorBox" role="alert">
          {error}
        </div>
      )}
      {success && (
        <div className="successBox" role="status">
          {success}
        </div>
      )}

      <section className="pageHeaderRow">
        <div>
          <p className="eyebrow">PAYMENT / MANUAL CLAIMS</p>
          <h1>Manual Claims</h1>
          <p className="muted">
            Klaim manual untuk atribusi pembayaran. Lifecycle dikanonikan oleh
            backend; frontend hanya membuat dan meredeem.
          </p>
        </div>
      </section>

      <section className="inlineStats">
        <div className="inlineStat">
          <span>Total</span>
          <strong>{claims.length}</strong>
        </div>
        <div className="inlineStat isWarning">
          <span>Pending</span>
          <strong>{pendingCount}</strong>
        </div>
        <div className="inlineStat isWarning">
          <span>Processing</span>
          <strong>{processingCount}</strong>
        </div>
        <div className="inlineStat isSuccess">
          <span>Completed</span>
          <strong>{completedCount}</strong>
        </div>
      </section>

      <section className="card cardTable">
        <div className="tableToolbar">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">CLAIMS</p>
              <h2>Daftar Claim</h2>
            </div>
            <span className="panelMeta">{claims.length} item</span>
          </div>

          <form className="toolbarForm" onSubmit={applyFilter}>
            <label className="toolbarField">
              <span>Search</span>
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Claim code, paket, transaction..."
              />
            </label>
            <label className="toolbarField">
              <span>Status</span>
              <Select
                value={statusFilter}
                onChange={setStatusFilter}
                options={[
                  { value: "", label: "Semua" },
                  { value: "pending", label: "Pending" },
                  { value: "processing", label: "Processing" },
                  { value: "completed", label: "Completed" },
                  { value: "cancelled", label: "Cancelled" },
                ]}
              />
            </label>
            <button type="submit">Terapkan Filter</button>
          </form>
        </div>

        <div className="dataTableWrap">
          <table className="dataTable">
            <thead>
              <tr>
                <th>Claim Code</th>
                <th>Paket</th>
                <th data-align="right">Amount</th>
                <th>User</th>
                <th>Transaction</th>
                <th>Status</th>
                <th>Aksi</th>
              </tr>
            </thead>

            <tbody>
              {claims.length === 0 && (
                <tr>
                  <td colSpan={7}>
                    <div className="emptyState">
                      <strong>Claim tidak ditemukan.</strong>
                      <span>
                        Buat claim baru atau ubah filter untuk melihat claim
                        lain.
                      </span>
                    </div>
                  </td>
                </tr>
              )}

              {claims.map((claim) => (
                <tr
                  className={claimIsQuiet(claim.status) ? "isQuiet" : undefined}
                  key={claim.claim_code}
                >
                  <td>
                    <strong className="mono">{claim.claim_code}</strong>
                  </td>

                  <td className="muted">{claim.package_name_snapshot}</td>

                  <td data-align="right" className="mono">
                    {rupiah(claim.amount)}
                  </td>

                  <td className="mono muted">
                    {claim.claimed_user_id ?? "-"}
                  </td>

                  <td className="mono muted">
                    {claim.transaction_code ?? "-"}
                  </td>

                  <td>
                    <span
                      className={`pill tableBadge ${claimStatusClass(claim.status)}`}
                    >
                      {claim.status}
                    </span>
                  </td>

                  <td>
                    <div className="botActions">
                      <Link
                        href={`/admin/payment/manual-claims/${encodeURIComponent(claim.claim_code)}`}
                        className="secondaryButton smallButton"
                      >
                        Detail / Redeem
                      </Link>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="opsSplit">
        <section className="card cardDense">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">CREATE CLAIM</p>
              <h2>Buat Manual Claim</h2>
            </div>
          </div>

          <form className="adminForm adminFormDense" onSubmit={submitCreate}>
            <label htmlFor="manual-claim-package">Package</label>
            <Select
              id="manual-claim-package"
              value={pkgId}
              onChange={setPkgId}
              options={[
                { value: "", label: "-- Pilih package --" },
                ...packages.map((pkg) => ({
                  value: String(pkg.id),
                  label: `#${pkg.id} · ${pkg.nama ?? "Tanpa nama"}`,
                })),
              ]}
            />

            <label htmlFor="manual-claim-amount">Amount (IDR)</label>
            <input
              id="manual-claim-amount"
              type="number"
              min="0"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
            />

            <label htmlFor="manual-claim-note">Customer Note (opsional)</label>
            <input
              id="manual-claim-note"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              maxLength={500}
            />

            <label htmlFor="manual-claim-owner-password">
              Password OWNER saat ini
            </label>
            <input
              id="manual-claim-owner-password"
              type="password"
              value={ownerPassword}
              onChange={(e) => setOwnerPassword(e.target.value)}
              autoComplete="current-password"
            />

            <button type="submit" disabled={busy || ownerPassword.length === 0}>
              {busy ? "Memproses..." : "Buat Claim"}
            </button>
          </form>

          {created && (
            <div className="moduleList">
              <div className="moduleRow">
                <span>Claim Code</span>
                <strong className="mono">{created.claim.claim_code}</strong>
              </div>
              <div className="moduleRow">
                <span>Status</span>
                <span
                  className={`pill tableBadge ${claimStatusClass(created.claim.status)}`}
                >
                  {created.claim.status}
                </span>
              </div>
            </div>
          )}
        </section>

        <section className="card cardDense">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">REDEEM CLAIM</p>
              <h2>Redeem ke User</h2>
            </div>
          </div>

          <form className="adminForm adminFormDense" onSubmit={submitRedeem}>
            <label htmlFor="redeem-code">Claim Code</label>
            <input
              id="redeem-code"
              className="mono"
              value={redeemCode}
              onChange={(e) => setRedeemCode(e.target.value)}
              placeholder="WCL-..."
            />

            <label htmlFor="redeem-user">Target User ID</label>
            <input
              id="redeem-user"
              type="number"
              value={redeemUser}
              onChange={(e) => setRedeemUser(e.target.value)}
            />

            <label htmlFor="redeem-confirm">Ketik REDEEM untuk konfirmasi</label>
            <input
              id="redeem-confirm"
              className="confirmInput"
              value={redeemConfirm}
              onChange={(e) => setRedeemConfirm(e.target.value)}
              placeholder="REDEEM"
              autoComplete="off"
            />

            <label htmlFor="redeem-owner-password">
              Password OWNER saat ini
            </label>
            <input
              id="redeem-owner-password"
              type="password"
              value={ownerPassword}
              onChange={(e) => setOwnerPassword(e.target.value)}
              autoComplete="current-password"
            />

            <button
              type="submit"
              disabled={
                redeemBusy ||
                redeemConfirm !== "REDEEM" ||
                ownerPassword.length === 0
              }
            >
              {redeemBusy ? "Memproses..." : "Redeem Claim"}
            </button>
          </form>

          {redeemed && (
            <>
              <div className="moduleList">
                <div className="moduleRow">
                  <span>Transaction</span>
                  <strong className="mono">
                    {redeemed.transaction.transaction_code ??
                      `#${redeemed.transaction.id}`}
                  </strong>
                </div>
                <div className="moduleRow">
                  <span>Action</span>
                  <strong>
                    {redeemed.action.action_type} /{" "}
                    {redeemed.action.action_status}
                  </strong>
                </div>
              </div>

              <div className="botActions">
                <Link
                  href={`/admin/payment/transactions/${redeemed.transaction.id}`}
                  className="secondaryButton smallButton"
                >
                  Buka Transaksi
                </Link>
              </div>
            </>
          )}
        </section>
      </section>
    </AppShell>
  );
}
