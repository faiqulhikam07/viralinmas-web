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
          <div className="errorBox">
            {error}
          </div>
        )}
        <AdminContentLoading label="Manual Claim" rows={4} />
      </AppShell>
    );
  }

  return (
    <AppShell
      user={user}
      title="Manual Claim"
      subtitle={claim.claim_code}
    >
      <section className="grid">
        <section className="card">
          <p className="eyebrow">
            CLAIM
          </p>

          <h2>Informasi Claim</h2>

          <div className="moduleList">
            <div className="moduleRow">
              <span>Claim Code</span>
              <strong>
                {claim.claim_code}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Status</span>
              <strong>
                {claim.status}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Amount</span>
              <strong>
                {rupiah(claim.amount)}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Package ID</span>
              <strong>
                {claim.package_id}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Package</span>
              <strong>
                {
                  claim.package_name_snapshot
                }
              </strong>
            </div>
          </div>
        </section>

        <section className="card">
          <p className="eyebrow">
            CLAIM CONTEXT
          </p>

          <h2>User & Source</h2>

          <div className="moduleList">
            <div className="moduleRow">
              <span>Owner ID</span>
              <strong>
                {claim.owner_id}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Claimed User ID</span>
              <strong>
                {claim.claimed_user_id ??
                  "-"}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Transaction Code</span>
              <strong>
                {claim.transaction_code ??
                  "-"}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Created</span>
              <strong>
                {dateTime(
                  claim.created_at
                )}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Updated</span>
              <strong>
                {dateTime(
                  claim.updated_at
                )}
              </strong>
            </div>
          </div>
        </section>
      </section>

      <section className="card dashboardSection">
        <p className="eyebrow">
          CUSTOMER NOTE
        </p>

        <h2>Catatan</h2>

        <p className="muted">
          {claim.customer_note ??
            "Tidak ada catatan."}
        </p>
      </section>

      {user.role === "OWNER" &&
        claim.status !== "completed" &&
        claim.status !== "cancelled" && (
          <section className="card dashboardSection">
            <p className="eyebrow">
              OWNER REDEEM
            </p>

            <h2>Redeem Claim</h2>

            {redeemError && (
              <div className="errorBox">
                {redeemError}
              </div>
            )}

            <form
              className="adminForm"
              onSubmit={submitRedeem}
            >
              <label>
                Target User ID
              </label>

              <input
                type="number"
                value={redeemUserId}
                onChange={(e) =>
                  setRedeemUserId(
                    e.target.value
                  )
                }
                placeholder="Telegram User ID"
              />

              <label>
                Ketik REDEEM untuk konfirmasi
              </label>

              <input
                value={redeemConfirm}
                onChange={(e) =>
                  setRedeemConfirm(
                    e.target.value
                  )
                }
                placeholder="REDEEM"
                autoComplete="off"
              />

              <button
                disabled={
                  redeemBusy ||
                  redeemConfirm !==
                    "REDEEM"
                }
              >
                {redeemBusy
                  ? "Memproses..."
                  : "Redeem Claim"}
              </button>
            </form>

            {redeemResult && (
              <div
                className="moduleList"
                style={{
                  marginTop: "12px",
                }}
              >
                <div className="moduleRow">
                  <span>
                    Transaction
                  </span>

                  <strong>
                    {redeemResult.transaction
                      .transaction_code ??
                      `#${redeemResult.transaction.id}`}
                  </strong>
                </div>

                <div className="moduleRow">
                  <span>Action</span>

                  <strong>
                    {
                      redeemResult.action
                        .action_type
                    }{" "}
                    /{" "}
                    {
                      redeemResult.action
                        .action_status
                    }
                  </strong>
                </div>

                <Link
                  href={`/admin/payment/transactions/${redeemResult.transaction.id}`}
                  className="secondaryButton smallButton"
                >
                  Buka Transaksi
                </Link>
              </div>
            )}
          </section>
        )}

      <div style={{ marginTop: "20px" }}>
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