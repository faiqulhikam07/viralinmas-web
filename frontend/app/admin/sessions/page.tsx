"use client";

import {
  useEffect,
  useState,
} from "react";
import { useRouter } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import {
  AdminSessionInfo,
  AdminSessionsData,
  AuthUser,
  getMe,
  getMySessions,
  revokeAllOtherSessions,
  revokeMySession,
} from "@/lib/api";

export default function SessionsPage() {
  const router = useRouter();

  const [user, setUser] = useState<AuthUser | null>(null);
  const [sessions, setSessions] = useState<AdminSessionsData | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function loadSessions() {
    const response = await getMySessions();
    setSessions(response.data);
  }

  useEffect(() => {
    getMe()
      .then(async (me) => {
        setUser(me.data);
        await loadSessions();
      })
      .catch(() => router.replace("/login"));
  }, [router]);

  async function revoke(sessionId: number) {
    setError("");
    setBusy(true);
    try {
      await revokeMySession(sessionId);
      await loadSessions();
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal mencabut session."
      );
    } finally {
      setBusy(false);
    }
  }

  async function revokeOthers() {
    setError("");
    setBusy(true);
    try {
      await revokeAllOtherSessions();
      await loadSessions();
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal mencabut session lain."
      );
    } finally {
      setBusy(false);
    }
  }

  if (!user || !sessions) {
    return (
      <main className="loadingPage">
        Memuat session...
      </main>
    );
  }

  const activeSessions = sessions.sessions.filter(
    (s) => !s.revoked_at
  );

  return (
    <AppShell
      user={user}
      title="Keamanan Session"
      subtitle="Kelola session login aktif akun Anda"
    >
      {error && (
        <div className="errorBox" role="alert">
          {error}
        </div>
      )}

      <section className="card">
        <p className="eyebrow">ACTIVE SESSIONS</p>
        <h2>{activeSessions.length} Session Aktif</h2>

        <div className="moduleList">
          {activeSessions.length === 0 && (
            <div className="moduleRow">
              <span className="muted">
                Tidak ada session aktif.
              </span>
            </div>
          )}

          {activeSessions.map((session: AdminSessionInfo) => (
            <div className="moduleRow" key={session.id}>
              <div>
                <strong>
                  {session.is_current
                    ? "Session saat ini (perangkat ini)"
                    : `Session #${session.id}`}
                </strong>

                <span>
                  {session.ip_address ?? "IP tidak diketahui"}
                </span>

                <span className="muted">
                  {session.user_agent
                    ? session.user_agent.slice(0, 80)
                    : "User agent tidak diketahui"}
                </span>

                <span>
                  Dibuat:{" "}
                  {new Date(
                    session.created_at
                  ).toLocaleString("id-ID")}
                </span>

                <span>
                  Kedaluwarsa:{" "}
                  {new Date(
                    session.expires_at
                  ).toLocaleString("id-ID")}
                </span>
              </div>

              {!session.is_current && (
                <button
                  className="secondaryButton smallButton"
                  disabled={busy}
                  onClick={() => revoke(session.id)}
                >
                  Cabut
                </button>
              )}
            </div>
          ))}
        </div>
      </section>

      <section className="card">
        <p className="eyebrow">LOGOUT OTHERS</p>
        <h2>Logout Semua Perangkat Lain</h2>

        <p className="muted">
          Akan mencabut session aktif lain milik akun Anda,
          namun tetap mempertahankan session pada perangkat
          ini.
        </p>

        <button
          className="secondaryButton"
          disabled={busy || activeSessions.length <= 1}
          onClick={revokeOthers}
        >
          Logout Semua Perangkat Lain
        </button>
      </section>
    </AppShell>
  );
}