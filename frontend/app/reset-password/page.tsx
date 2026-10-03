"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";

import { confirmPasswordReset } from "@/lib/auth-lifecycle";

export default function ResetPasswordPage() {
  const [token, setToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined") {
      return;
    }
    setToken(new URLSearchParams(window.location.search).get("token") ?? "");
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setMessage("");
    setLoading(true);
    try {
      const response = await confirmPasswordReset(token.trim(), newPassword);
      setMessage(response.data.message);
      setToken("");
      setNewPassword("");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Reset password gagal.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="loginShell">
      <form className="loginCard" onSubmit={submit} aria-labelledby="resetPasswordTitle">
        <div className="loginBrand">
          <span className="loginBrandMark" aria-hidden="true">V</span>
          <div>
            <strong>VIRALINMAS</strong>
            <span>Owner Control Panel</span>
          </div>
        </div>

        <h1 id="resetPasswordTitle">Reset Password</h1>
        <p className="subtitle">
          Token sekali pakai dan kedaluwarsa otomatis. Semua session lama dicabut setelah reset.
        </p>

        {error && <div className="errorBox" role="alert">{error}</div>}
        {message && <div className="successBox" role="status">{message}</div>}

        <label htmlFor="resetToken">Token reset</label>
        <input
          id="resetToken"
          name="token"
          value={token}
          onChange={(event) => setToken(event.target.value)}
          autoComplete="off"
          required
        />

        <label htmlFor="resetNewPassword">Password baru (min 12 karakter)</label>
        <input
          id="resetNewPassword"
          name="new_password"
          type="password"
          value={newPassword}
          onChange={(event) => setNewPassword(event.target.value)}
          autoComplete="new-password"
          minLength={12}
          required
        />

        <button type="submit" disabled={loading || !token.trim() || newPassword.length < 12}>
          {loading ? "Memproses..." : "Ganti Password"}
        </button>

        <p className="loginMeta"><Link href="/login">Kembali ke login</Link></p>
      </form>
    </main>
  );
}
