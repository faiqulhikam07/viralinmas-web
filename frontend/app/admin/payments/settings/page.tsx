"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import { AdminContentLoading } from "@/components/admin-content-loading";
import { AuthUser, getMe } from "@/lib/api";
import {
  GlobalPaymentMethods,
  getGlobalPaymentMethods,
  updateGlobalPaymentMethods,
} from "@/lib/commerce-global-payment-settings";

export default function GlobalPaymentSettingsPage() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [current, setCurrent] = useState<GlobalPaymentMethods | null>(null);
  const [qris, setQris] = useState(false);
  const [dana, setDana] = useState(false);
  const [password, setPassword] = useState("");
  const [reason, setReason] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    let cancelled = false;
    async function bootstrap() {
      try {
        const me = (await getMe()).data;
        if (cancelled) return;
        setUser(me);
        if (me.role !== "OWNER") return;
        const methods = (await getGlobalPaymentMethods()).data;
        if (cancelled) return;
        setCurrent(methods);
        setQris(methods.qris_enabled);
        setDana(methods.dana_enabled);
      } catch (err) {
        if (!cancelled) {
          const status = (err as { status?: number }).status;
          if (status === 401) router.replace("/login");
          else setError(err instanceof Error ? err.message : "Gagal memuat pengaturan.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void bootstrap();
    return () => { cancelled = true; };
  }, [router]);

  async function save(e: FormEvent) {
    e.preventDefault();
    if (!current || busy) return;
    if (!password || reason.trim().length < 3 || confirmation !== "UBAH") {
      setError("Masukkan password OWNER, alasan minimal 3 karakter, dan ketik UBAH.");
      return;
    }
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const updated = (await updateGlobalPaymentMethods({
        qris_enabled: qris,
        dana_enabled: dana,
        owner_password: password,
        reason: reason.trim(),
        confirmation: "UBAH",
      })).data;
      setCurrent(updated);
      setQris(updated.qris_enabled);
      setDana(updated.dana_enabled);
      setReason("");
      setConfirmation("");
      setMessage("Pengaturan pembayaran WEB tersimpan dan berlaku untuk checkout baru.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Pengaturan gagal disimpan.");
    } finally {
      setPassword("");
      setBusy(false);
    }
  }

  return (
    <AppShell user={user} title="Metode Pembayaran WEB"
      subtitle="Satu konfigurasi global untuk semua checkout Commerce WEB">
      {loading ? (
        <AdminContentLoading label="Metode Pembayaran WEB" rows={3} />
      ) : user?.role !== "OWNER" ? (
        <section className="card"><h1>Hanya OWNER</h1><p className="muted">
          Pengaturan ini tidak dapat diubah oleh ADMIN.
        </p></section>
      ) : (
        <>
          <section className="pageHeaderRow">
            <div>
              <p className="eyebrow">COMMERCE / GLOBAL SETTINGS</p>
              <h1>Metode Pembayaran WEB</h1>
              <p className="muted">Berlaku untuk semua produk WEB yang sudah diizinkan dijual.
                Pengaturan pembayaran Telegram Bot masing-masing tidak berubah.</p>
              <Link className="secondaryButton" href="/admin/payments">Kembali ke Payments</Link>
            </div>
          </section>
          {error && <div className="errorBox" role="alert">{error}</div>}
          {message && <p role="status">{message}</p>}
          {current && <form className="card cardDense" onSubmit={(e) => void save(e)}>
            <h2>Pembayaran manual</h2>
            <p className="muted">Mematikan metode menolak checkout baru. Pembayaran lama
              dan bukti yang menunggu review tidak dihapus.</p>
            <div className="moduleList">
              <label className="moduleRow">
                <span><strong>QRIS Manual</strong><br />
                  <small>{current.qris_ready ? "Instruksi siap" : "Konfigurasi QRIS/allowlist belum siap"}</small>
                </span>
                <input type="checkbox" checked={qris}
                  disabled={busy || (!current.qris_ready && !qris)}
                  onChange={(e) => setQris(e.target.checked)} />
              </label>
              <label className="moduleRow">
                <span><strong>DANA Manual</strong><br />
                  <small>{current.dana_ready ? "Instruksi siap" : "Konfigurasi DANA/allowlist belum siap"}</small>
                </span>
                <input type="checkbox" checked={dana}
                  disabled={busy || (!current.dana_ready && !dana)}
                  onChange={(e) => setDana(e.target.checked)} />
              </label>
              <div className="moduleRow">
                <span><strong>Payment Gateway</strong><br /><small>Belum tersedia — PARKIR</small></span>
                <span className="pill">OFF</span>
              </div>
            </div>
            <h2>Konfirmasi OWNER</h2>
            <p className="muted">Tindakan dicatat dalam audit log. Isi semua kolom sebelum menyimpan.</p>
            <label htmlFor="payment-method-reason">Alasan perubahan</label>
            <textarea id="payment-method-reason" value={reason}
              onChange={(e) => setReason(e.target.value)}
              minLength={3} maxLength={500} required disabled={busy}
              placeholder="Contoh: Menonaktifkan QRIS sementara" />
            <label htmlFor="payment-method-confirmation">Ketik UBAH untuk konfirmasi</label>
            <input id="payment-method-confirmation" value={confirmation}
              onChange={(e) => setConfirmation(e.target.value)}
              required disabled={busy} autoComplete="off" placeholder="UBAH" />
            <label htmlFor="payment-method-owner-password">Password OWNER</label>
            <input id="payment-method-owner-password" type="password" value={password}
              onChange={(e) => setPassword(e.target.value)}
              required disabled={busy} autoComplete="current-password" />
            <div className="botActions">
              <button type="submit" disabled={busy || (qris === current.qris_enabled && dana === current.dana_enabled)}>
                {busy ? "Menyimpan…" : "Simpan Perubahan"}
              </button>
            </div>
          </form>}
        </>
      )}
    </AppShell>
  );
}
