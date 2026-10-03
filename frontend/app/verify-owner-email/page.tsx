"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";

import { verifyOwnerEmail } from "@/lib/auth-lifecycle";

function tokenFromLocation(): string {
  if (typeof window === "undefined") {
    return "";
  }
  return new URLSearchParams(window.location.search).get("token") ?? "";
}

export default function VerifyOwnerEmailPage() {
  const [token, setToken] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    setToken(tokenFromLocation());
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setMessage("");
    setLoading(true);
    try {
      const response = await verifyOwnerEmail(token.trim());
      setMessage(response.data.message);
      setToken("");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Verifikasi email gagal.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="loginShell">
      <form className="loginCard" onSubmit={submit} aria-labelledby="verifyTitle">
        <div className="loginBrand">
          <span className="loginBrandMark" aria-hidden="true">V</span>
          <div>
            <strong>VIRALINMAS</strong>
            <span>Owner Control Panel</span>
          </div>
        </div>

        <h1 id="verifyTitle">Verifikasi Email OWNER</h1>
        <p className="subtitle">
          Tempel token sekali pakai dari email verifikasi. Token kedaluwarsa otomatis.
        </p>

        {error && <div className="errorBox" role="alert">{error}</div>}
        {message && <div className="successBox" role="status">{message}</div>}

        <label htmlFor="verifyToken">Token verifikasi</label>
        <input
          id="verifyToken"
          name="token"
          value={token}
          onChange={(event) => setToken(event.target.value)}
          autoComplete="off"
          required
        />

        <button type="submit" disabled={loading || !token.trim()}>
          {loading ? "Memproses..." : "Verifikasi Email"}
        </button>

        <p className="loginMeta"><Link href="/login">Kembali ke login</Link></p>
      </form>
    </main>
  );
}
