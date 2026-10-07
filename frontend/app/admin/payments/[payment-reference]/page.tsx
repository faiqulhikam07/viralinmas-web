"use client";

import Link from "next/link";
import { use, useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { AdminContentLoading } from "@/components/admin-content-loading";
import { AppShell } from "@/components/app-shell";
import { AuthUser, getMe } from "@/lib/api";
import {
  CommercePayment,
  getPayment,
  getManualReview,
  getManualProof,
  decideManual,
  ManualReview,
  rupiah,
} from "@/lib/commerce-payments";

function dateTime(value: string | null) {
  if (!value) return "-";
  return new Date(value).toLocaleString("id-ID");
}

function statusPill(status: CommercePayment["status"]): string {
  if (status === "PAID") return "online";
  if (status === "INITIATED" || status === "PENDING") return "pending";
  return "offline";
}

export default function AdminPaymentDetailPage({
  params,
}: {
  params: Promise<{ "payment-reference": string }>;
}) {
  const { "payment-reference": reference } = use(params);
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [payment, setPayment] = useState<CommercePayment | null>(null);
  const [review, setReview] = useState<ManualReview | null>(null);
  const [ownerPassword, setOwnerPassword] = useState("");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadPayment = useCallback(async (isOwner: boolean) => {
    const response = await getPayment(reference);
    setPayment(response.data);
    if (isOwner && response.data.provider_code.startsWith("MANUAL_")) {
      setReview((await getManualReview(reference)).data);
    }
  }, [reference]);

  async function openProof() {
    try {
      const blob = await getManualProof(reference);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      const extension = { "image/png": "png", "image/jpeg": "jpg", "application/pdf": "pdf" }[blob.type] ?? "bin";
      link.download = `commerce-proof-${reference}.${extension}`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (e) { setError(e instanceof Error ? e.message : "Bukti gagal dibuka."); }
  }

  async function decide(action: "approve" | "reject") {
    if (!ownerPassword || reason.trim().length < 3) { setError("Password OWNER dan alasan minimal 3 karakter wajib diisi."); return; }
    setBusy(true); setError("");
    try {
      await decideManual(reference, action, ownerPassword, reason);
      await loadPayment(true);
      setReason("");
    } catch (e) { setError(e instanceof Error ? e.message : "Keputusan gagal."); }
    finally { setOwnerPassword(""); setBusy(false); }
  }

  useEffect(() => {
    let cancelled = false;

    async function bootstrap() {
      try {
        const me = await getMe();
        if (cancelled) return;
        setUser(me.data);
        try {
          await loadPayment(me.data.role === "OWNER");
        } catch (e) {
          if (!cancelled) {
            setError(e instanceof Error ? e.message : "Gagal memuat payment.");
          }
        }
      } catch {
        router.replace("/login");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    bootstrap();
    return () => {
      cancelled = true;
    };
  }, [router, loadPayment]);

  if (loading || !user) {
    return (
      <AppShell
        user={user}
        title="Payment Detail"
        subtitle="Detail payment commerce dan review manual OWNER"
      >
        <AdminContentLoading label="Payment Detail" rows={4} />
      </AppShell>
    );
  }

  return (
    <AppShell
      user={user}
      title="Payment Detail"
      subtitle="Detail payment commerce dan review manual OWNER"
    >
      {error && (
        <div className="errorBox" role="alert">
          {error}
        </div>
      )}

      {payment && (
        <>
          <section className="pageHeaderRow">
            <div>
              <p className="eyebrow">PAYMENT / DETAIL</p>
              <h1 className="mono">{payment.payment_reference}</h1>
              <p className="muted">
                {payment.status} · {rupiah(payment.amount)}
              </p>
            </div>
          </section>

          <section className="inlineStats">
            <div className="inlineStat">
              <span>Status</span>
              <strong>{payment.status}</strong>
            </div>
            <div className="inlineStat isSuccess">
              <span>Nominal ({payment.currency})</span>
              <strong>{rupiah(payment.amount)}</strong>
            </div>
            <div className="inlineStat">
              <span>Provider</span>
              <strong>{payment.provider_code}</strong>
            </div>
            <div className="inlineStat">
              <span>Kedaluwarsa</span>
              <strong>{dateTime(payment.expires_at)}</strong>
            </div>
          </section>

          <section className="opsSplit">
            <section className="card cardDense">
              <div className="panelHeading">
                <div>
                  <p className="eyebrow">PAYMENT</p>
                  <h2>Detail Payment</h2>
                </div>
                <span
                  className={`pill tableBadge ${statusPill(payment.status)}`}
                >
                  {payment.status}
                </span>
              </div>

              <div className="moduleList">
                <div className="moduleRow">
                  <span>Reference</span>
                  <strong className="mono">
                    {payment.payment_reference}
                  </strong>
                </div>
                <div className="moduleRow">
                  <span>Status</span>
                  <span
                    className={`pill tableBadge ${statusPill(payment.status)}`}
                  >
                    {payment.status}
                  </span>
                </div>
                <div className="moduleRow">
                  <span>Nominal ({payment.currency})</span>
                  <strong className="mono">{rupiah(payment.amount)}</strong>
                </div>
                <div className="moduleRow">
                  <span>Provider</span>
                  <strong className="mono">
                    {payment.provider_code}
                    {payment.provider_payment_id
                      ? ` · ${payment.provider_payment_id}`
                      : ""}
                  </strong>
                </div>
                <div className="moduleRow">
                  <span>Kedaluwarsa</span>
                  <strong>{dateTime(payment.expires_at)}</strong>
                </div>
              </div>
            </section>

            <section className="card cardDense">
              <div className="panelHeading">
                <div>
                  <p className="eyebrow">RELASI</p>
                  <h2>Order &amp; Metadata</h2>
                </div>
              </div>

              <div className="moduleList">
                <div className="moduleRow">
                  <span>Order</span>
                  <Link
                    href={`/admin/orders/${payment.order_id}`}
                    className="secondaryButton smallButton mono"
                  >
                    {payment.order_reference}
                  </Link>
                </div>
                <div className="moduleRow">
                  <span>Order ID</span>
                  <strong className="mono">{payment.order_id}</strong>
                </div>
                <div className="moduleRow">
                  <span>Dibuat</span>
                  <strong className="muted">
                    {dateTime(payment.created_at)}
                  </strong>
                </div>
                <div className="moduleRow">
                  <span>Diperbarui</span>
                  <strong className="muted">
                    {dateTime(payment.updated_at)}
                  </strong>
                </div>
              </div>
            </section>
          </section>

          {user.role === "OWNER" && review && (
            <section className="card cardDense">
              <h2>Review pembayaran manual</h2>
              <p>Metode: {review.method} · Bukti: {review.review_status} · Payment: {review.payment_status}</p>
              {review.decision_reason && <p>Alasan keputusan: {review.decision_reason}</p>}
              {review.proof_available && <button className="secondaryButton" type="button" onClick={() => void openProof()}>Unduh bukti</button>}
              {review.review_status === "REVIEW" && (
                <div className="moduleList">
                  <label>Alasan keputusan <input value={reason} maxLength={500} onChange={(event) => setReason(event.target.value)} /></label>
                  <label>Password OWNER <input type="password" autoComplete="current-password" value={ownerPassword} onChange={(event) => setOwnerPassword(event.target.value)} /></label>
                  <div className="botActions">
                    <button type="button" disabled={busy} onClick={() => void decide("approve")}>Approve</button>
                    <button type="button" className="dangerButton" disabled={busy} onClick={() => void decide("reject")}>Reject</button>
                  </div>
                </div>
              )}
            </section>
          )}

          <div className="botActions">
            <Link href="/admin/payments" className="secondaryButton">
              Kembali ke Payments
            </Link>
          </div>
        </>
      )}
    </AppShell>
  );
}