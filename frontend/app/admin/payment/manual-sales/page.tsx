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
  const [ownerPassword, setOwnerPassword] = useState("");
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
    if (ownerPassword.length === 0) {
      setError("Password OWNER wajib diisi.");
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
        owner_password: ownerPassword,
        proof_file_id: cleanProof,
      });
      stableRequestRef.current = null;
      setResult(response.data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Manual sale gagal.");
    } finally {
      setOwnerPassword("");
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
      {error && (
        <div className="errorBox" role="alert">
          {error}
        </div>
      )}

      <section className="pageHeaderRow">
        <div>
          <p className="eyebrow">PAYMENT / MANUAL SALES</p>
          <h1>Manual Sale</h1>
          <p className="muted">
            Harga/finalisasi dihitung backend. Frontend hanya mengirim user,
            package, dan amount.
          </p>
        </div>
      </section>

      <section className="inlineStats">
        <div className="inlineStat">
          <span>Target user</span>
          <strong>{userIdInput || "-"}</strong>
        </div>
        <div className="inlineStat">
          <span>Package</span>
          <strong>{selectedPkg ? `#${selectedPkg.id}` : "-"}</strong>
        </div>
        <div className="inlineStat">
          <span>Harga paket</span>
          <strong>{selectedPkg ? rupiah(selectedPkg.harga) : "-"}</strong>
        </div>
        <div className="inlineStat isSuccess">
          <span>Amount dikirim</span>
          <strong>{amount ? rupiah(Number(amount)) : "-"}</strong>
        </div>
      </section>

      <section className="opsLayout">
        <section className="card cardDense">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">OWNER WORKFLOW</p>
              <h2>Buat Manual Sale</h2>
            </div>
            <span className="panelMeta">OWNER only</span>
          </div>

          <div className="noteBox info">
            <strong>Backend adalah source of truth.</strong>
            Harga dan finalisasi dihitung backend; frontend hanya mengirim user,
            package, dan amount.
          </div>

          <form className="adminForm adminFormDense" onSubmit={submit}>
            <label htmlFor="manual-sale-user">Target User ID (Telegram)</label>
            <div className="inputSuffix">
              <input
                id="manual-sale-user"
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
            {userCheck && <p className="fieldHint">{userCheck}</p>}

            <label htmlFor="manual-sale-package">
              Package (pilih dari daftar)
            </label>
            <Select
              id="manual-sale-package"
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

            <label htmlFor="manual-sale-amount">Amount (IDR)</label>
            <input
              id="manual-sale-amount"
              type="number"
              min="0"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              placeholder="50000"
            />

            <label htmlFor="manual-sale-note">Owner Note (opsional)</label>
            <input
              id="manual-sale-note"
              value={ownerNote}
              onChange={(e) => setOwnerNote(e.target.value)}
              placeholder="Catatan owner"
              maxLength={500}
            />

            <label htmlFor="manual-sale-proof">Proof File ID (opsional)</label>
            <input
              id="manual-sale-proof"
              value={proofFileId}
              onChange={(e) => setProofFileId(e.target.value)}
              placeholder="Telegram file_id bukti"
              maxLength={500}
            />

            <label
              style={{ display: "flex", alignItems: "center", gap: "10px" }}
            >
              <input
                type="checkbox"
                checked={confirmed}
                onChange={(e) => setConfirmed(e.target.checked)}
                style={{ width: "auto" }}
              />
              <span>
                Saya OWNER dan menyetujui penjualan manual ini.
              </span>
            </label>

            <label htmlFor="manual-sale-owner-password">
              Password OWNER saat ini
            </label>
            <input
              id="manual-sale-owner-password"
              type="password"
              value={ownerPassword}
              onChange={(e) => setOwnerPassword(e.target.value)}
              autoComplete="current-password"
            />

            <button type="submit" disabled={busy || !confirmed || ownerPassword.length === 0}>
              {busy ? "Memproses..." : "Submit Manual Sale"}
            </button>
          </form>
        </section>

        <section className="card cardDense">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">RESULT</p>
              <h2>Hasil Manual Sale</h2>
            </div>
            {result && <span className="panelMeta">Transaction</span>}
          </div>

          {!result ? (
            <div className="emptyState">
              <strong>Belum ada hasil.</strong>
              <span>
                Submit form untuk melihat transaction dan action yang dibuat.
              </span>
            </div>
          ) : (
            <>
              <div className={`noteBox ${result.replayed ? "info" : "success"}`}>
                <strong>
                  {result.replayed ? "Replay (sudah ada)" : "Manual Sale Berhasil"}
                </strong>
                {result.replayed
                  ? " Operasi dengan request_id yang sama sudah ada."
                  : " Transaction dan action berhasil dibuat."}
              </div>

              <div className="moduleList">
                <div className="moduleRow">
                  <span>Request ID</span>
                  <strong className="mono">{result.request_id}</strong>
                </div>
                <div className="moduleRow">
                  <span>Transaction</span>
                  <strong className="mono">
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

              <div className="botActions">
                <Link
                  href={`/admin/payment/transactions/${result.transaction.id}`}
                  className="secondaryButton smallButton"
                >
                  Buka Transaksi
                </Link>
                {result.transaction.user_id && (
                  <Link
                    href={`/admin/payment/users/${result.transaction.user_id}`}
                    className="secondaryButton smallButton"
                  >
                    Buka User
                  </Link>
                )}
              </div>
            </>
          )}
        </section>
      </section>
    </AppShell>
  );
}
