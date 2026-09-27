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

  return (
    <AppShell
      user={user}
      title="Manual Claims"
      subtitle="OWNER only · lifecycle backend canonical"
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

      <section className="grid">
        <section className="card">
          <p className="eyebrow">CREATE CLAIM</p>
          <h2>Buat Manual Claim</h2>
          <form className="adminForm" onSubmit={submitCreate}>
            <label>Package</label>
            <Select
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
            <label>Amount (IDR)</label>
            <input
              type="number"
              min="0"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
            />
            <label>Customer Note (opsional)</label>
            <input
              value={note}
              onChange={(e) => setNote(e.target.value)}
              maxLength={500}
            />
            <button disabled={busy}>
              {busy ? "Memproses..." : "Buat Claim"}
            </button>
          </form>
          {created && (
            <div className="moduleList" style={{ marginTop: "12px" }}>
              <div className="moduleRow">
                <span>Claim Code</span>
                <strong>{created.claim.claim_code}</strong>
              </div>
              <div className="moduleRow">
                <span>Status</span>
                <strong>{created.claim.status}</strong>
              </div>
            </div>
          )}
        </section>

        <section className="card">
          <p className="eyebrow">REDEEM CLAIM</p>
          <h2>Redeem ke User</h2>
          <form className="adminForm" onSubmit={submitRedeem}>
            <label>Claim Code</label>
            <input
              value={redeemCode}
              onChange={(e) => setRedeemCode(e.target.value)}
              placeholder="WCL-..."
            />
            <label>Target User ID</label>
            <input
              type="number"
              value={redeemUser}
              onChange={(e) => setRedeemUser(e.target.value)}
            />
            <label>Ketik REDEEM untuk konfirmasi</label>
            <input
              value={redeemConfirm}
              onChange={(e) => setRedeemConfirm(e.target.value)}
              placeholder="REDEEM"
              autoComplete="off"
            />
            <button disabled={redeemBusy || redeemConfirm !== "REDEEM"}>
              {redeemBusy ? "Memproses..." : "Redeem Claim"}
            </button>
          </form>
          {redeemed && (
            <div className="moduleList" style={{ marginTop: "12px" }}>
              <div className="moduleRow">
                <span>Transaction</span>
                <strong>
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
              <Link
                href={`/admin/payment/transactions/${redeemed.transaction.id}`}
                className="secondaryButton smallButton"
              >
                Buka Transaksi
              </Link>
            </div>
          )}
        </section>
      </section>

      <section className="card dashboardSection">
        <p className="eyebrow">PENDING / REDEEMABLE</p>
        <h2>Daftar Claim</h2>
        <form className="adminForm" onSubmit={applyFilter}>
          <label>Search</label>
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Claim code, paket, transaction..."
          />
          <label>Status</label>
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
          <button>Terapkan Filter</button>
        </form>
        <div className="moduleList" style={{ marginTop: "14px" }}>
          {claims.length === 0 && (
            <div className="moduleRow">
              <span className="muted">Claim tidak ditemukan.</span>
            </div>
          )}
          {claims.map((claim) => (
            <div className="moduleRow" key={claim.claim_code}>
              <div>
                <strong>{claim.claim_code}</strong>
                <span>
                  {claim.package_name_snapshot} · {rupiah(claim.amount)}
                </span>
                <span>
                  User: {claim.claimed_user_id ?? "-"} · Tx:{" "}
                  {claim.transaction_code ?? "-"}
                </span>
              </div>
              <div className="botActions">
                <span
                  className={`pill ${claim.status === "completed" ? "online" : claim.status === "pending" ? "degraded" : "unknown"}`}
                >
                  {claim.status}
                </span>
                <Link
                  href={`/admin/payment/manual-claims/${encodeURIComponent(claim.claim_code)}`}
                  className="secondaryButton smallButton"
                >
                  Detail / Redeem
                </Link>
              </div>
            </div>
          ))}
        </div>
      </section>
    </AppShell>
  );
}
