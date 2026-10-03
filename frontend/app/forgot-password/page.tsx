"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";

import { requestPasswordReset } from "@/lib/auth-lifecycle";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setMessage("");
    setLoading(true);
    try {
      const response = await requestPasswordReset(email);
      setMessage(response.data.message);
      setEmail("");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Permintaan reset gagal.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="loginShell">
      <form className="loginCard" onSubmit={submit} aria-labelledby="resetTitle">
        <div className="loginBrand">
          <span className="loginBrandMark" aria-hidden="true">V</span>
          <div>
            <strong>VIRALINMAS</strong>
            <span>Owner Control Panel</span>
          </div>
        </div>

        <h1 id="resetTitle">Lupa Password</h1>
        <p className="subtitle">
          Masukkan email akun internal. Respons tidak akan mengungkap apakah email terdaftar.
        </p>

        {error && <div className="errorBox" role="alert">{error}</div>}
        {message && <div className="successBox" role="status">{message}</div>}

        <label htmlFor="resetEmail">Email</label>
        <input
          id="resetEmail"
          type="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          autoComplete="email"
          required
        />

        <button type="submit" disabled={loading}>
          {loading ? "Memproses..." : "Kirim Link Reset"}
        </button>

        <p className="loginMeta"><Link href="/login">Kembali ke login</Link></p>
      </form>
    </main>
  );
}
