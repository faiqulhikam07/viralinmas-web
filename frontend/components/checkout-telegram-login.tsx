"use client";

import { useEffect, useRef, useState } from "react";

import {
  exchangeCustomerTelegramLogin,
  getCustomerTelegramLoginStatus,
  requestCustomerTelegramLogin,
} from "@/lib/customer-portal";

type Props = {
  onAuthenticated: () => void;
};

export function CheckoutTelegramLogin({ onAuthenticated }: Props) {
  const botUsername =
    process.env.NEXT_PUBLIC_CUSTOMER_LOGIN_BOT_USERNAME?.trim() ?? "";
  const [state, setState] = useState<
    "idle" | "opening" | "pending" | "exchanging" | "error" | "expired"
  >("idle");
  const [message, setMessage] = useState("");
  const [telegramUrl, setTelegramUrl] = useState("");
  const challengeRef = useRef<string | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const attemptsRef = useRef(0);

  useEffect(() => {
    return () => {
      if (timerRef.current) clearTimeout(timerRef.current);
    };
  }, []);

  function poll(challenge: string) {
    if (timerRef.current) clearTimeout(timerRef.current);
    attemptsRef.current += 1;
    if (attemptsRef.current > 80) {
      setState("expired");
      setMessage("Waktu login habis. Silakan coba lagi.");
      return;
    }
    timerRef.current = setTimeout(async () => {
      if (challengeRef.current !== challenge) return;
      try {
        const status = await getCustomerTelegramLoginStatus(challenge);
        if (status.data.status === "PENDING") {
          poll(challenge);
          return;
        }
        if (status.data.status !== "VERIFIED") {
          setState("expired");
          setMessage("Permintaan login tidak lagi aktif. Silakan coba lagi.");
          return;
        }
        setState("exchanging");
        await exchangeCustomerTelegramLogin(challenge);
        onAuthenticated();
      } catch (error) {
        setState("error");
        setMessage(
          error instanceof Error
            ? error.message
            : "Login Telegram gagal. Silakan coba lagi.",
        );
      }
    }, 1500);
  }

  async function start() {
    if (!botUsername) {
      setState("error");
      setMessage("Login Telegram belum dikonfigurasi.");
      return;
    }
    setState("opening");
    setMessage("");
    try {
      const response = await requestCustomerTelegramLogin();
      const challenge = response.data.challenge;
      challengeRef.current = challenge;
      attemptsRef.current = 0;
      setTelegramUrl(
        `https://t.me/${encodeURIComponent(botUsername)}?start=${encodeURIComponent(response.data.start_parameter)}`,
      );
      setState("pending");
      poll(challenge);
    } catch (error) {
      setState("error");
      setMessage(
        error instanceof Error
          ? error.message
          : "Tidak dapat memulai login Telegram.",
      );
    }
  }

  function retry() {
    challengeRef.current = null;
    attemptsRef.current = 0;
    setTelegramUrl("");
    setMessage("");
    setState("idle");
  }

  return (
    <section aria-labelledby="checkout-login-title">
      <h2 id="checkout-login-title">Masuk untuk melanjutkan</h2>
      <p>
        Identitas Telegram digunakan agar pesanan dan status pembayaran hanya
        dapat dilihat oleh Anda.
      </p>
      {state === "pending" && (
        <p role="status">Buka Telegram, tekan Start, lalu kembali ke sini.</p>
      )}
      {state === "exchanging" && <p role="status">Menyelesaikan login…</p>}
      {message && <p role="alert">{message}</p>}
      <div>
        {telegramUrl && state === "pending" ? (
          <a href={telegramUrl} target="_blank" rel="noreferrer">
            Buka Telegram
          </a>
        ) : (
          <button
            type="button"
            disabled={state === "opening" || state === "exchanging"}
            onClick={start}
          >
            {state === "opening" ? "Menyiapkan…" : "Login dengan Telegram"}
          </button>
        )}
        {(state === "error" || state === "expired") && (
          <button type="button" onClick={retry}>
            Coba lagi
          </button>
        )}
      </div>
    </section>
  );
}

