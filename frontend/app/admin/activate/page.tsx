"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";

import { API_BASE_URL, ApiResponse } from "@/lib/api";

async function activateAdmin(token: string, newPassword: string) {
  const response = await fetch(`${API_BASE_URL}/admins/invites/activate`, {
    method: "POST",
    credentials: "include",
    cache: "no-store",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token, new_password: newPassword }),
  });
  if (!response.ok) {
    const error = (await response.json().catch(() => null)) as {
      detail?: string;
    } | null;
    throw new Error(error?.detail ?? `Request failed (${response.status})`);
  }
  return response.json() as Promise<ApiResponse<unknown>>;
}

export default function AdminActivatePage() {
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
      await activateAdmin(token.trim(), newPassword);
      setMessage("ADMIN berhasil diaktivasi. Silakan login dengan password baru.");
      setToken("");
      setNewPassword("");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Aktivasi ADMIN gagal.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="loginShell">
      <form className="loginCard" onSubmit={submit} aria-labelledby="adminActivateTitle">
        <div className="loginBrand">
          <span className="loginBrandMark" aria-hidden="true">V</span>
          <div>
            <strong>VIRALINMAS</strong>
            <span>Owner Control Panel</span>
          </div>
        </div>

        <h1 id="adminActivateTitle">Aktivasi ADMIN</h1>
        <p className="subtitle">
          Token sekali pakai dan kedaluwarsa otomatis. ADMIN tanpa privilege sampai ACTIVE.
        </p>

        {error && <div className="errorBox" role="alert">{error}</div>}
        {message && <div className="successBox" role="status">{message}</div>}

        <label htmlFor="adminActivateToken">Token undangan</label>
        <input
          id="adminActivateToken"
          value={token}
          onChange={(event) => setToken(event.target.value)}
          autoComplete="off"
          required
        />

        <label htmlFor="adminActivatePassword">Password baru (min 12 karakter)</label>
        <input
          id="adminActivatePassword"
          type="password"
          value={newPassword}
          onChange={(event) => setNewPassword(event.target.value)}
          autoComplete="new-password"
          minLength={12}
          required
        />

        <button type="submit" disabled={loading || !token.trim() || newPassword.length < 12}>
          {loading ? "Memproses..." : "Aktifkan ADMIN"}
        </button>

        <p className="loginMeta"><Link href="/login">Kembali ke login</Link></p>
      </form>
    </main>
  );
}
