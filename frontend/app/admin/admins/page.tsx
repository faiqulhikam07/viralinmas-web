"use client";

import {
  FormEvent,
  useEffect,
  useState,
} from "react";
import { useRouter } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import {
  AdminData,
  AuthUser,
  createAdmin,
  getAdmins,
  getMe,
  updateAdminStatus,
} from "@/lib/api";

export default function AdminsPage() {
  const router = useRouter();

  const [user, setUser] = useState<AuthUser | null>(null);
  const [admins, setAdmins] = useState<AdminData[]>([]);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  async function loadAdmins() {
    const response = await getAdmins();
    setAdmins(response.data);
  }

  useEffect(() => {
    getMe()
      .then(async (response) => {
        if (response.data.role !== "OWNER") {
          router.replace("/admin");
          return;
        }

        setUser(response.data);
        await loadAdmins();
      })
      .catch(() => router.replace("/login"));
  }, [router]);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError("");
    setSaving(true);

    try {
      await createAdmin(username, password);

      setUsername("");
      setPassword("");

      await loadAdmins();
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal membuat ADMIN."
      );
    } finally {
      setSaving(false);
    }
  }

  async function toggleAdmin(admin: AdminData) {
    setError("");

    try {
      await updateAdminStatus(
        admin.id,
        !admin.is_active
      );

      await loadAdmins();
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal mengubah ADMIN."
      );
    }
  }

  if (!user) {
    return (
      <main className="loadingPage">
        Memuat admin...
      </main>
    );
  }

  return (
    <AppShell
      user={user}
      title="Admin Management"
      subtitle="Kelola akses OWNER dan ADMIN"
    >
      {error && (
        <div className="errorBox">
          {error}
        </div>
      )}

      <section className="grid">
        <section className="card">
          <p className="eyebrow">CREATE ADMIN</p>
          <h2>Tambah Admin</h2>

          <form
            className="adminForm"
            onSubmit={submit}
          >
            <label>Username</label>

            <input
              value={username}
              onChange={(e) =>
                setUsername(e.target.value)
              }
              required
            />

            <label>Password</label>

            <input
              type="password"
              value={password}
              onChange={(e) =>
                setPassword(e.target.value)
              }
              minLength={12}
              required
            />

            <button disabled={saving}>
              {saving
                ? "Menyimpan..."
                : "Buat ADMIN"}
            </button>
          </form>
        </section>

        <section className="card">
          <p className="eyebrow">ADMIN USERS</p>
          <h2>Daftar Admin</h2>

          <div className="moduleList">
            {admins.map((admin) => (
              <div
                className="moduleRow"
                key={admin.id}
              >
                <div>
                  <strong>{admin.username}</strong>

                  <span>
                    {admin.role} ·{" "}
                    {admin.is_active
                      ? "Aktif"
                      : "Nonaktif"}
                  </span>
                </div>

                {admin.role === "ADMIN" && (
                  <button
                    className="secondaryButton smallButton"
                    onClick={() =>
                      toggleAdmin(admin)
                    }
                  >
                    {admin.is_active
                      ? "Nonaktifkan"
                      : "Aktifkan"}
                  </button>
                )}
              </div>
            ))}
          </div>
        </section>
      </section>
    </AppShell>
  );
}