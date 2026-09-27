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
  VipPackage,
  getMe,
  getPaymentPackages,
  getPaymentUser,
} from "@/lib/api";
import {
  ManualSaleResult,
  createManualSale,
  newRequestId,
} from "@/lib/payment-manual-operations";

function rupiah(value: number | null) {
  if (value === null) return "-";
  return new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency: "IDR",
    maximumFractionDigits: 0,
  }).format(value);
}

export default function ManualSalePage() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [packages, setPackages] = useState<VipPackage[]>([]);
  const [userIdInput, setUserIdInput] = useState("");
  const [packageId, setPackageId] = useState("");
  const [amount, setAmount] = useState("");
  const [ownerNote, setOwnerNote] = useState("");
  const [proofFileId, setProofFileId] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [result, setResult] = useState<ManualSaleResult | null>(null);
  const [userCheck, setUserCheck] = useState("");
  const stableRequestRef = useRef<{ key: string; id: string } | null>(null);

  useEffect(() => {
    getMe()
      .then(async (me) => {
        if (me.data.role !== "OWNER") {
          router.replace("/admin/payment");
          return;
        }
        setUser(me.data);
        const pkgs = await getPaymentPackages();
        setPackages(pkgs.data);
        const initialUserId = new URLSearchParams(
          window.location.search
        ).get("user_id");
        if (initialUserId && /^\d+$/.test(initialUserId)) {
          setUserIdInput(initialUserId);
        }
      })
      .catch(() => router.replace("/login"))
      .finally(() => setLoading(false));
  }, [router]);

  const selectedPkg = packages.find((p) => String(p.id) === packageId) ?? null;

  async function checkUser() {
    setUserCheck("");
    const id = Number(userIdInput);
    if (!Number.isInteger(id) || id <= 0) {
      setUserCheck("User ID harus angka Telegram User ID yang valid.");
      return;
    }
    try {
      const u = await getPaymentUser(id);
      setUserCheck(
        `Ditemukan: ${u.data.first_name ?? "Telegram User"}${u.data.username ? ` / @${u.data.username.replace(/^@/, "")}` : ""}`
      );
    } catch (e) {
      setUserCheck(
        e instanceof Error ? e.message : "User tidak ditemukan."
      );
    }
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setError("");
    setResult(null);
    const uid = Number(userIdInput);
    const pid = Number(packageId);
    const amt = Number(amount);
    if (!Number.isInteger(uid) || uid <= 0) {
      setError("User ID harus angka valid.");
      return;
    }
    if (!Number.isInteger(pid) || pid <= 0 || !selectedPkg) {
      setError("Pilih package dari daftar. Tidak boleh input manual.");
      return;
    }
    if (!Number.isInteger(amt) || amt < 0) {
      setError("Amount harus angka 0 atau lebih.");
      return;
    }
    if (!confirmed) {
      setError("Centang konfirmasi OWNER sebelum submit.");
      return;
    }
    const cleanNote = ownerNote.trim() || null;
    const cleanProof = proofFileId.trim() || null;
    const payloadKey = JSON.stringify({
      user_id: uid,
      package_id: pid,
      amount: amt,
      owner_note: cleanNote,
      proof_file_id: cleanProof,
    });
    if (
      !stableRequestRef.current ||
      stableRequestRef.current.key !== payloadKey
    ) {
      stableRequestRef.current = {
        key: payloadKey,
        id: newRequestId("manual-sale"),
      };
    }
    const requestId = stableRequestRef.current.id;
    setBusy(true);
    try {
      const response = await createManualSale({
        request_id: requestId,
        user_id: uid,
        package_id: pid,
        amount: amt,
        owner_note: cleanNote,
        proof_file_id: cleanProof,
      });
      stableRequestRef.current = null;
      setResult(response.data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Manual sale gagal.");
    } finally {
      setBusy(false);
    }
  }

  if (loading || !user) {
    return (
      <AppShell
        user={user}
        title="Manual Sale"
        subtitle="OWNER only · backend sebagai source of truth"
      >
        <AdminContentLoading label="Manual Sale" rows={4} />
      </AppShell>
    );
  }

  return (
    <AppShell
      user={user}
      title="Manual Sale"
      subtitle="OWNER only · backend sebagai source of truth"
    >
      {error && <div className="errorBox">{error}</div>}

      <section className="card dashboardSection">
        <p className="eyebrow">OWNER WORKFLOW</p>
        <h2>Buat Manual Sale</h2>
        <p className="muted">
          Harga/finalisasi dihitung backend. Frontend hanya mengirim user,
          package, dan amount.
        </p>
        <form className="adminForm" onSubmit={submit}>
          <label>Target User ID (Telegram)</label>
          <div style={{ display: "flex", gap: "10px" }}>
            <input
              type="number"
              value={userIdInput}
              onChange={(e) => setUserIdInput(e.target.value)}
              placeholder="Contoh: 990000001"
            />
            <button
              type="button"
              className="secondaryButton"
              onClick={checkUser}
            >
              Cek User
            </button>
          </div>
          {userCheck && <p className="muted">{userCheck}</p>}

          <label>Package (pilih dari daftar)</label>
          <Select
            value={packageId}
            onChange={(v) => {
              setPackageId(v);
              const pkg = packages.find(
                (p) => String(p.id) === v
              );
              if (pkg && pkg.harga !== null) setAmount(String(pkg.harga));
            }}
            options={[
              { value: "", label: "-- Pilih package --" },
              ...packages.map((pkg) => ({
                value: String(pkg.id),
                label: `#${pkg.id} · ${pkg.nama ?? "Tanpa nama"} · ${rupiah(pkg.harga)}`,
              })),
            ]}
          />

          <label>Amount (IDR)</label>
          <input
            type="number"
            min="0"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            placeholder="50000"
          />

          <label>Owner Note (opsional)</label>
          <input
            value={ownerNote}
            onChange={(e) => setOwnerNote(e.target.value)}
            placeholder="Catatan owner"
            maxLength={500}
          />

          <label>Proof File ID (opsional)</label>
          <input
            value={proofFileId}
            onChange={(e) => setProofFileId(e.target.value)}
            placeholder="Telegram file_id bukti"
            maxLength={500}
          />

          {selectedPkg && (
            <div className="moduleList" style={{ marginTop: "12px" }}>
              <div className="moduleRow">
                <span>Target</span>
                <strong>{userIdInput || "-"}</strong>
              </div>
              <div className="moduleRow">
                <span>Package</span>
                <strong>
                  {selectedPkg.nama} (#{selectedPkg.id})
                </strong>
              </div>
              <div className="moduleRow">
                <span>Harga paket</span>
                <strong>{rupiah(selectedPkg.harga)}</strong>
              </div>
              <div className="moduleRow">
                <span>Amount dikirim</span>
                <strong>{amount ? rupiah(Number(amount)) : "-"}</strong>
              </div>
            </div>
          )}

          <label
            style={{ display: "flex", alignItems: "center", gap: "10px" }}
          >
            <input
              type="checkbox"
              checked={confirmed}
              onChange={(e) => setConfirmed(e.target.checked)}
              style={{ width: "auto" }}
            />
            Saya OWNER dan menyetujui penjualan manual ini.
          </label>

          <button disabled={busy || !confirmed}>
            {busy ? "Memproses..." : "Submit Manual Sale"}
          </button>
        </form>
      </section>

      {result && (
        <section className="card dashboardSection">
          <p className="eyebrow">RESULT</p>
          <h2>
            {result.replayed ? "Replay (sudah ada)" : "Manual Sale Berhasil"}
          </h2>
          <div className="moduleList">
            <div className="moduleRow">
              <span>Request ID</span>
              <strong>{result.request_id}</strong>
            </div>
            <div className="moduleRow">
              <span>Transaction</span>
              <strong>
                {result.transaction.transaction_code ??
                  `#${result.transaction.id}`}
              </strong>
            </div>
            <div className="moduleRow">
              <span>Status transaksi</span>
              <strong>{result.transaction.status ?? "-"}</strong>
            </div>
            <div className="moduleRow">
              <span>Action</span>
              <strong>
                {result.action.action_type} / {result.action.action_status}
              </strong>
            </div>
          </div>
          <div style={{ marginTop: "14px", display: "flex", gap: "10px" }}>
            <Link
              href={`/admin/payment/transactions/${result.transaction.id}`}
              className="secondaryButton"
            >
              Buka Transaksi
            </Link>
            {result.transaction.user_id && (
              <Link
                href={`/admin/payment/users/${result.transaction.user_id}`}
                className="secondaryButton"
              >
                Buka User
              </Link>
            )}
          </div>
        </section>
      )}
    </AppShell>
  );
}
