"use client";

import Link from "next/link";
import {
  useEffect,
  useRef,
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
  ManualClaim,
  getMe,
  getPaymentManualClaim,
} from "@/lib/api";
import {
  ManualClaimRedeemResult,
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

function dateTime(value: string | null) {
  if (!value) return "-";

  return new Date(value).toLocaleString(
    "id-ID"
  );
}

function claimStatusClass(status: string) {
  if (status === "completed") return "completed";
  if (status === "pending") return "pending";
  if (status === "processing") return "processing";
  if (status === "cancelled") return "cancelled";
  return "neutral";
}

export default function ManualClaimDetailPage() {
  const params = useParams();
  const router = useRouter();

  const rawCode = Array.isArray(
    params.claim_code
  )
    ? params.claim_code[0]
    : params.claim_code;

  const claimCode = String(
    rawCode ?? ""
  );

  const [user, setUser] =
    useState<AuthUser | null>(null);

  const [claim, setClaim] =
    useState<ManualClaim | null>(null);

  const [error, setError] = useState("");
  const [redeemUserId, setRedeemUserId] =
    useState("");
  const [redeemConfirm, setRedeemConfirm] =
    useState("");

  const [
    ownerPassword,
    setOwnerPassword,
  ] =
    useState("");

  const [redeemBusy, setRedeemBusy] =
    useState(false);
  const [redeemResult, setRedeemResult] =
    useState<ManualClaimRedeemResult | null>(
      null
    );
  const [redeemError, setRedeemError] =
    useState("");
  const stableRedeemRef = useRef<{ key: string; id: string } | null>(null);

  async function submitRedeem(
    e: React.FormEvent
  ) {
    e.preventDefault();
    if (redeemBusy) return;
    setRedeemError("");
    setRedeemResult(null);
    const uid = Number(redeemUserId);
    if (
      !Number.isInteger(uid) ||
      uid <= 0
    ) {
      setRedeemError(
        "Redeem User ID harus angka valid."
      );
      return;
    }
    if (redeemConfirm !== "REDEEM") {
      setRedeemError(
        'Ketik "REDEEM" untuk konfirmasi.'
      );
      return;
    }
    if (ownerPassword.length === 0) {
      setRedeemError(
        "Password OWNER wajib diisi."
      );
      return;
    }
    const payloadKey = JSON.stringify({ claim_code: claimCode, user_id: uid });
    if (
      !stableRedeemRef.current ||
      stableRedeemRef.current.key !== payloadKey
    ) {
      stableRedeemRef.current = {
        key: payloadKey,
        id: newRequestId("manual-redeem"),
      };
    }
    const requestId = stableRedeemRef.current.id;
    setRedeemBusy(true);
    try {
      const response =
        await redeemManualClaim(
          claimCode,
          {
            request_id: requestId,
            user_id: uid,
            owner_password:
              ownerPassword,
          }
        );
      stableRedeemRef.current = null;
      setRedeemResult(response.data);
      const refreshed =
        await getPaymentManualClaim(
          claimCode
        );
      setClaim(refreshed.data);
    } catch (e) {
      setRedeemError(
        e instanceof Error
          ? e.message
          : "Redeem gagal."
      );
    } finally {
      setOwnerPassword("");
      setRedeemBusy(false);
    }
  }

  useEffect(() => {
    if (!claimCode) {
      router.replace("/admin/payment");
      return;
    }

    Promise.all([
      getMe(),
      getPaymentManualClaim(claimCode),
    ])
      .then(([me, claimData]) => {
        setUser(me.data);
        setClaim(claimData.data);
      })
      .catch((e) => {
        setError(
          e instanceof Error
            ? e.message
            : "Gagal memuat claim."
        );

        getMe().catch(() => {
          router.replace("/login");
        });
      });
  }, [claimCode, router]);

  if (!user || !claim) {
    return (
      <AppShell
        user={user}
        title="Manual Claim"
        subtitle={claim ? claim.claim_code : `Claim ${claimCode}`}
      >
        {error && (
          <div className="errorBox" role="alert">
            {error}
          </div>
        )}
        <AdminContentLoading label="Manual Claim" rows={4} />
      </AppShell>
    );
  }

  const canRedeem =
    user.role === "OWNER" &&
    claim.status !== "completed" &&
    claim.status !== "cancelled";

  return (
    <AppShell
      user={user}
      title="Manual Claim"
      subtitle={claim.claim_code}
    >
      {error && (
        <div className="errorBox" role="alert">
          {error}
        </div>
      )}

      <section className="pageHeaderRow">
        <div>
          <p className="eyebrow">PAYMENT / MANUAL CLAIM</p>
          <h1 className="mono">{claim.claim_code}</h1>
          <p className="muted">
            {claim.package_name_snapshot} · {claim.status}
          </p>
        </div>
      </section>

      <section className="inlineStats">
        <div className="inlineStat isSuccess">
          <span>Amount</span>
          <strong>{rupiah(claim.amount)}</strong>
        </div>
        <div className="inlineStat">
          <span>Status</span>
          <strong>{claim.status}</strong>
        </div>
        <div className="inlineStat">
          <span>Claimed user</span>
          <strong>{claim.claimed_user_id ?? "-"}</strong>
        </div>
        <div className="inlineStat">
          <span>Created</span>
          <strong>{dateTime(claim.created_at)}</strong>
        </div>
      </section>

      <section className="opsSplit">
        <section className="card cardDense">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">IDENTITAS</p>
              <h2>Informasi Claim</h2>
            </div>
            <span
              className={`pill tableBadge ${claimStatusClass(claim.status)}`}
            >
              {claim.status}
            </span>
          </div>

          <div className="moduleList">
            <div className="moduleRow">
              <span>Claim Code</span>
              <strong className="mono">{claim.claim_code}</strong>
            </div>

            <div className="moduleRow">
              <span>Status</span>
              <span
                className={`pill tableBadge ${claimStatusClass(claim.status)}`}
              >
                {claim.status}
              </span>
            </div>

            <div className="moduleRow">
              <span>Amount</span>
              <strong className="mono">{rupiah(claim.amount)}</strong>
            </div>

            <div className="moduleRow">
              <span>Package ID</span>
              <strong className="mono">{claim.package_id}</strong>
            </div>

            <div className="moduleRow">
              <span>Package</span>
              <strong>{claim.package_name_snapshot}</strong>
            </div>
          </div>
        </section>

        <section className="card cardDense">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">KONTEKS</p>
              <h2>User &amp; Source</h2>
            </div>
          </div>

          <div className="moduleList">
            <div className="moduleRow">
              <span>Owner ID</span>
              <strong className="mono">{claim.owner_id}</strong>
            </div>

            <div className="moduleRow">
              <span>Claimed User ID</span>
              <strong className="mono">{claim.claimed_user_id ?? "-"}</strong>
            </div>

            <div className="moduleRow">
              <span>Transaction Code</span>
              <strong className="mono">
                {claim.transaction_code ?? "-"}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Created</span>
              <strong>{dateTime(claim.created_at)}</strong>
            </div>

            <div className="moduleRow">
              <span>Updated</span>
              <strong>{dateTime(claim.updated_at)}</strong>
            </div>
          </div>
        </section>
      </section>

      <section className="card cardDense">
        <div className="panelHeading">
          <div>
            <p className="eyebrow">CUSTOMER NOTE</p>
            <h2>Catatan</h2>
          </div>
        </div>

        {claim.customer_note ? (
          <div className="noteBox">
            <p>{claim.customer_note}</p>
          </div>
        ) : (
          <div className="emptyState">
            <strong>Tidak ada catatan.</strong>
            <span>
              Claim ini dibuat tanpa catatan customer.
            </span>
          </div>
        )}
      </section>

      {canRedeem && (
        <section className="card cardDense">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">OWNER REDEEM</p>
              <h2>Redeem Claim</h2>
            </div>
          </div>

          {redeemError && (
            <div className="errorBox" role="alert">
              {redeemError}
            </div>
          )}

          <form
            className="adminForm adminFormDense"
            onSubmit={submitRedeem}
          >
            <label htmlFor="claim-redeem-user">
              Target User ID
            </label>

            <input
              id="claim-redeem-user"
              type="number"
              value={redeemUserId}
              onChange={(e) =>
                setRedeemUserId(
                  e.target.value
                )
              }
              placeholder="Telegram User ID"
            />

            <label htmlFor="claim-redeem-confirm">
              Ketik REDEEM untuk konfirmasi
            </label>

            <input
              id="claim-redeem-confirm"
              className="confirmInput"
              value={redeemConfirm}
              onChange={(e) =>
                setRedeemConfirm(
                  e.target.value
                )
              }
              placeholder="REDEEM"
              autoComplete="off"
            />

            <label htmlFor="claim-redeem-password">
              Password OWNER saat ini
            </label>

            <input
              id="claim-redeem-password"
              type="password"
              value={ownerPassword}
              onChange={(e) =>
                setOwnerPassword(
                  e.target.value
                )
              }
              autoComplete="current-password"
            />

            <button
              type="submit"
              disabled={
                redeemBusy ||
                redeemConfirm !==
                  "REDEEM" ||
                ownerPassword.length ===
                  0
              }
            >
              {redeemBusy
                ? "Memproses..."
                : "Redeem Claim"}
            </button>
          </form>

          {redeemResult && (
            <>
              <div className="noteBox success">
                <strong>Redeem berhasil.</strong>
                {redeemResult.replayed
                  ? " Operasi yang sama sudah ada (replay)."
                  : " Claim berhasil diredeem ke user."}
              </div>

              <div className="moduleList">
                <div className="moduleRow">
                  <span>Transaction</span>
                  <strong className="mono">
                    {redeemResult.transaction
                      .transaction_code ??
                      `#${redeemResult.transaction.id}`}
                  </strong>
                </div>

                <div className="moduleRow">
                  <span>Action</span>
                  <strong>
                    {redeemResult.action.action_type} /{" "}
                    {redeemResult.action.action_status}
                  </strong>
                </div>
              </div>

              <div className="botActions">
                <Link
                  href={`/admin/payment/transactions/${redeemResult.transaction.id}`}
                  className="secondaryButton smallButton"
                >
                  Buka Transaksi
                </Link>
              </div>
            </>
          )}
        </section>
      )}

      <div className="botActions">
        <Link
          href="/admin/payment/manual-claims"
          className="secondaryButton"
        >
          Kembali ke Manual Claims
        </Link>
      </div>
    </AppShell>
  );
}
