"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { getMe, login } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    getMe()
      .then(() => router.replace("/admin"))
      .catch(() => {
        // Stay on login page when no valid session exists.
      });
  }, [router]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setLoading(true);
    try {
      // The backward-compatible API field is still named `username`, but the
      // backend accepts username or verified email. Production OWNER rollout
      // can later enforce verified-email-only login without changing this UI.
      await login(identifier, password);
      await getMe();
      setIdentifier("");
      setPassword("");
      router.replace("/admin");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Login gagal.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="loginShell">
      <form className="loginCard" onSubmit={submit} aria-labelledby="loginTitle">
        <div className="loginBrand">
          <span className="loginBrandMark" aria-hidden="true">V</span>
          <div>
            <strong>VIRALINMAS</strong>
            <span>Owner Control Panel</span>
          </div>
        </div>

        <h1 id="loginTitle">Management Login</h1>
        <p className="subtitle">Internal Management Platform · Web 1.0A</p>

        {error && <div className="errorBox" role="alert">{error}</div>}

        <label htmlFor="loginIdentifier">Email / Username</label>
        <input
          id="loginIdentifier"
          name="username"
          value={identifier}
          onChange={(event) => setIdentifier(event.target.value)}
          autoComplete="username"
          aria-invalid={error ? true : undefined}
          autoFocus
          required
        />

        <label htmlFor="loginPassword">Password</label>
        <input
          id="loginPassword"
          name="password"
          type="password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          autoComplete="current-password"
          aria-invalid={error ? true : undefined}
          required
        />

        <button type="submit" disabled={loading}>
          {loading && <span aria-hidden="true" className="spinner" />}
          {loading ? "Memproses..." : "Login"}
        </button>

        <p className="loginMeta">
          <Link href="/forgot-password">Lupa password?</Link>
        </p>
        <p className="loginMeta">Akses terbatas untuk operator internal.</p>
      </form>
    </main>
  );
}
