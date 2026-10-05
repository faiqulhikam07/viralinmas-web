"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { CustomerAppShell } from "@/components/customer-app-shell";
import {
  getCustomerMe,
  listCustomerOrders,
  listCustomerPayments,
  listCustomerRentalEntitlements,
  listCustomerSourceEntitlements,
  CustomerMe,
  CustomerOrder,
  CustomerPayment,
  rupiah,
  formatDate,
  statusLabel,
  statusPillClass,
  exchangeCustomerTelegramLogin,
  getCustomerTelegramLoginStatus,
  requestCustomerTelegramLogin,
} from "@/lib/customer-portal";

function LoadingPage() {
  return (
    <main className="loadingPage">
      <span className="spinner" /> Memuat portal...
    </main>
  );
}

function AuthRequired() {
  const botUsername = process.env.NEXT_PUBLIC_CUSTOMER_LOGIN_BOT_USERNAME?.trim() ?? "";
  const [state, setState] = useState<
    "idle" | "opening" | "pending" | "exchanging" | "error" | "expired" | "consumed"
  >("idle");
  const [message, setMessage] = useState("");
  const [telegramUrl, setTelegramUrl] = useState("");
  const challengeRef = useRef<string | null>(null);
  const requestInFlightRef = useRef(false);
  const exchangeInFlightRef = useRef(false);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const pollAttemptsRef = useRef(0);
  const mountedRef = useRef(true);
  const maxPollAttempts = 80;

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      if (timerRef.current) clearTimeout(timerRef.current);
    };
  }, []);

  function clearPolling() {
    if (timerRef.current) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  }

  function scheduleStatusPoll(challenge: string) {
    clearPolling();
    pollAttemptsRef.current += 1;
    if (pollAttemptsRef.current > maxPollAttempts) {
      setState("expired");
      setMessage("Waktu login habis. Silakan coba lagi.");
      return;
    }
    timerRef.current = setTimeout(async () => {
      if (!mountedRef.current || challengeRef.current !== challenge) return;
      try {
        const response = await getCustomerTelegramLoginStatus(challenge);
        if (!mountedRef.current || challengeRef.current !== challenge) return;
        if (response.data.status === "PENDING") {
          setState("pending");
          scheduleStatusPoll(challenge);
          return;
        }
        if (response.data.status === "EXPIRED") {
          setState("expired");
          setMessage("Permintaan login sudah kedaluwarsa. Silakan coba lagi.");
          return;
        }
        if (response.data.status === "CONSUMED") {
          setState("consumed");
          setMessage("Permintaan login sudah digunakan. Silakan coba lagi.");
          return;
        }
        if (response.data.status !== "VERIFIED") {
          setState("error");
          setMessage("Status login tidak dikenali. Silakan coba lagi.");
          return;
        }
        if (exchangeInFlightRef.current) return;
        exchangeInFlightRef.current = true;
        setState("exchanging");
        await exchangeCustomerTelegramLogin(challenge);
        if (!mountedRef.current) return;
        clearPolling();
        window.location.assign("/app");
      } catch (error) {
        if (!mountedRef.current) return;
        setState("error");
        setMessage(
          error instanceof Error
            ? error.message
            : "Gagal memeriksa status login. Silakan coba lagi.",
        );
      }
    }, 1500);
  }

  async function startTelegramLogin() {
    if (requestInFlightRef.current || exchangeInFlightRef.current) return;
    if (!botUsername) {
      setState("error");
      setMessage("Login Telegram belum dikonfigurasi. Silakan coba lagi nanti.");
      return;
    }
    requestInFlightRef.current = true;
    setState("opening");
    setMessage("");
    try {
      const response = await requestCustomerTelegramLogin();
      if (!mountedRef.current) return;
      const challenge = response.data.challenge;
      challengeRef.current = challenge;
      pollAttemptsRef.current = 0;
      setTelegramUrl(
        `https://t.me/${encodeURIComponent(botUsername)}?start=${encodeURIComponent(response.data.start_parameter)}`,
      );
      setState("pending");
      scheduleStatusPoll(challenge);
    } catch (error) {
      if (!mountedRef.current) return;
      setState("error");
      setMessage(
        error instanceof Error
          ? error.message
          : "Gagal membuat permintaan login. Silakan coba lagi.",
      );
    } finally {
      requestInFlightRef.current = false;
    }
  }

  function retry() {
    clearPolling();
    challengeRef.current = null;
    pollAttemptsRef.current = 0;
    exchangeInFlightRef.current = false;
    setTelegramUrl("");
    setState("idle");
    setMessage("");
  }

  return (
    <main className="loadingPage" style={{ flexDirection: "column", gap: "1rem", textAlign: "center" }}>
      <div className="errorBox" role="alert" style={{ maxWidth: "32rem" }}>
        Anda perlu masuk melalui Telegram untuk membuka portal.
      </div>
      <div className="card" style={{ maxWidth: "32rem", width: "100%", padding: "1.5rem", textAlign: "left" }}>
        <h2 style={{ marginBottom: "0.5rem" }}>Login dengan Telegram</h2>
        <p style={{ color: "var(--muted-foreground)", marginBottom: "1rem" }}>
          Buka Login Bot, tekan Start, lalu kembali ke halaman ini.
        </p>
        {state === "pending" && (
          <p role="status" style={{ marginBottom: "1rem" }}>
            Menunggu konfirmasi Telegram…
          </p>
        )}
        {state === "exchanging" && (
          <p role="status" style={{ marginBottom: "1rem" }}>
            Menyelesaikan login…
          </p>
        )}
        {message && <div className="errorBox" role="alert">{message}</div>}
        <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap" }}>
          {telegramUrl && state === "pending" ? (
            <a className="secondaryButton" href={telegramUrl} target="_blank" rel="noreferrer">
              Buka Telegram
            </a>
          ) : (
            <button
              className="secondaryButton"
              disabled={state === "opening" || state === "exchanging"}
              onClick={startTelegramLogin}
              type="button"
            >
              {state === "opening" ? "Menyiapkan…" : "Login dengan Telegram"}
            </button>
          )}
          {["error", "expired", "consumed"].includes(state) && (
            <button className="secondaryButton" onClick={retry} type="button">
              Coba lagi
            </button>
          )}
        </div>
      </div>
      <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap", justifyContent: "center" }}>
        <Link href="/" className="secondaryButton">
          Kembali ke Beranda
        </Link>
        <Link href="/products" className="secondaryButton">
          Lihat Produk
        </Link>
      </div>
    </main>
  );
}

function LoadFailure({ message }: { message: string }) {
  return (
    <main className="loadingPage" style={{ flexDirection: "column", gap: "1rem", textAlign: "center" }}>
      <div className="errorBox" role="alert" style={{ maxWidth: "32rem" }}>
        {message}
      </div>
      <Link href="/" className="secondaryButton">
        Kembali ke Beranda
      </Link>
    </main>
  );
}

export default function CustomerAppPage() {
  const [user, setUser] = useState<CustomerMe | null>(null);
  const [orders, setOrders] = useState<CustomerOrder[]>([]);
  const [payments, setPayments] = useState<CustomerPayment[]>([]);
  const [sourceCount, setSourceCount] = useState<number | null>(null);
  const [rentalCount, setRentalCount] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [authError, setAuthError] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const me = await getCustomerMe();
        if (cancelled) return;
        setUser(me.data);

        const [ordersRes, paymentsRes] = await Promise.all([
          listCustomerOrders(),
          listCustomerPayments(),
        ]);
        if (cancelled) return;
        setOrders(ordersRes.data);
        setPayments(paymentsRes.data);

        const [sourceResult, rentalResult] = await Promise.allSettled([
          listCustomerSourceEntitlements(),
          listCustomerRentalEntitlements(),
        ]);
        if (cancelled) return;
        if (sourceResult.status === "fulfilled") {
          setSourceCount(sourceResult.value.data.length);
        }
        if (rentalResult.status === "fulfilled") {
          setRentalCount(rentalResult.value.data.length);
        }
      } catch (e) {
        if (!cancelled) {
          const err = e as { status?: number };
          if (err.status === 401) {
            setAuthError(true);
          } else {
            setError(
              e instanceof Error ? e.message : "Gagal memuat portal.",
            );
          }
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    load();
    return () => { cancelled = true; };
  }, []);

  if (loading) return <LoadingPage />;
  if (authError) return <AuthRequired />;
  if (!user) return <LoadFailure message={error || "Portal tidak dapat dimuat."} />;
  if (error) {
    return (
      <CustomerAppShell user={user}>
        <div className="errorBox" role="alert">{error}</div>
      </CustomerAppShell>
    );
  }

  const recentOrders = orders.slice(0, 5);
  const recentPayments = payments.slice(0, 5);

  return (
    <CustomerAppShell user={user}>
      <div className="pageIntro">
        <p className="subtitle">
          Selamat datang,{" "}
          <strong>
            {user.telegram_username
              ? `@${user.telegram_username}`
              : `Telegram ${user.telegram_user_id}`}
          </strong>
          . Berikut ringkasan akun dan transaksi Anda.
        </p>
      </div>

      <section className="card dashboardSection" aria-label="Profil customer">
        <div className="panelHeading">
          <div>
            <p className="eyebrow">PROFIL CUSTOMER</p>
            <h2>Identitas Telegram</h2>
          </div>
        </div>
        <div className="moduleList">
          <div className="moduleRow">
            <span>Username Telegram</span>
            <strong>
              {user.telegram_username ? `@${user.telegram_username}` : "Belum tersedia"}
            </strong>
          </div>
          <div className="moduleRow">
            <span>ID Telegram</span>
            <strong>{user.telegram_user_id}</strong>
          </div>
          {user.email && (
            <div className="moduleRow">
              <span>Email</span>
              <strong>{user.email}</strong>
            </div>
          )}
        </div>
      </section>

      <section className="dashboardKpiGrid" aria-label="Ringkasan akun">
        <div className="dashboardKpi">
          <span>Total Pesanan</span>
          <strong>{orders.length}</strong>
          <small>pesanan milik Anda</small>
        </div>
        <div className="dashboardKpi">
          <span>Total Pembayaran</span>
          <strong>{payments.length}</strong>
          <small>riwayat pembayaran Anda</small>
        </div>
        {sourceCount !== null && (
          <div className="dashboardKpi">
            <span>Source Code</span>
            <strong>{sourceCount}</strong>
            <small>hak akses source</small>
          </div>
        )}
        {rentalCount !== null && (
          <div className="dashboardKpi">
            <span>Rental</span>
            <strong>{rentalCount}</strong>
            <small>langganan rental</small>
          </div>
        )}
      </section>

      <div className="dashboardMainGrid">
        <div className="card dashboardPanel">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">PESANAN TERBARU</p>
              <h2>Pesanan Terakhir</h2>
            </div>
            <Link href="/app/orders" className="panelLink">
              Lihat semua <span aria-hidden="true">→</span>
            </Link>
          </div>
          {recentOrders.length === 0 ? (
            <div className="emptyState">Belum ada pesanan.</div>
          ) : (
            <div className="moduleList">
              {recentOrders.map((order) => (
                <div className="moduleRow" key={order.order_reference}>
                  <div>
                    <strong>{order.order_reference}</strong>
                    <span>
                      <span className={`pill ${statusPillClass(order.status)}`}>
                        {statusLabel(order.status)}
                      </span>{" "}
                      {rupiah(order.total_amount)} · {formatDate(order.created_at)}
                    </span>
                  </div>
                  <Link
                    href={`/app/orders/${encodeURIComponent(order.order_reference)}`}
                    className="secondaryButton smallButton"
                  >
                    Detail
                  </Link>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card dashboardPanel">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">PEMBAYARAN TERBARU</p>
              <h2>Pembayaran Terakhir</h2>
            </div>
            <Link href="/app/payments" className="panelLink">
              Lihat semua <span aria-hidden="true">→</span>
            </Link>
          </div>
          {recentPayments.length === 0 ? (
            <div className="emptyState">Belum ada pembayaran.</div>
          ) : (
            <div className="moduleList">
              {recentPayments.map((payment) => (
                <div className="moduleRow" key={payment.payment_reference}>
                  <div>
                    <strong>{payment.payment_reference}</strong>
                    <span>
                      <span className={`pill ${statusPillClass(payment.status)}`}>
                        {statusLabel(payment.status)}
                      </span>{" "}
                      {rupiah(payment.amount)} · {formatDate(payment.created_at)}
                    </span>
                  </div>
                  <Link
                    href={`/app/payments/${encodeURIComponent(payment.payment_reference)}`}
                    className="secondaryButton smallButton"
                  >
                    Detail
                  </Link>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {(sourceCount !== null || rentalCount !== null) && (
        <section className="card dashboardSection" aria-label="Akses customer">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">AKSES ANDA</p>
              <h2>Produk yang sudah terhubung</h2>
            </div>
          </div>
          <div className="moduleList">
            {sourceCount !== null && (
              <div className="moduleRow">
                <div>
                  <strong>Source Code</strong>
                  <span>{sourceCount === 0 ? "Belum ada hak akses source." : `${sourceCount} hak akses tersedia.`}</span>
                </div>
                <Link href="/app/purchases" className="secondaryButton smallButton">
                  Lihat
                </Link>
              </div>
            )}
            {rentalCount !== null && (
              <div className="moduleRow">
                <div>
                  <strong>Rental</strong>
                  <span>{rentalCount === 0 ? "Belum ada rental." : `${rentalCount} rental tersedia.`}</span>
                </div>
                <Link href="/app/rentals" className="secondaryButton smallButton">
                  Lihat
                </Link>
              </div>
            )}
          </div>
        </section>
      )}
    </CustomerAppShell>
  );
}
