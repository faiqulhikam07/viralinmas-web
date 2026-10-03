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
  API_BASE_URL,
  ApiResponse,
  AuthUser,
  getAdmins,
  getMe,
} from "@/lib/api";

const ADMIN_PERMISSIONS = [
  { value: "audit.read", label: "Baca Audit Log" },
  { value: "bots.read", label: "Baca Registry Bot" },
  { value: "customers.read", label: "Baca Customer" },
  { value: "dashboard.read", label: "Baca Dashboard" },
  { value: "analytics.read", label: "Baca Analytics" },
  { value: "operations.read", label: "Baca Monitoring & Operasional" },
  { value: "payment.read", label: "Baca Data Payment Bot" },
  { value: "commerce.read", label: "Baca Order & Payment Commerce" },
  { value: "catalog.read", label: "Baca Katalog Management" },
  { value: "bot_definitions.read", label: "Baca Definisi Bot" },
  { value: "bot_instances.read", label: "Baca Bot Instance" },
  { value: "support.read", label: "Baca Support" },
  { value: "transactions.read", label: "Baca Decision Transaksi" },
] as const;

type AdminWithPermissions = AdminData & {
  permissions?: string[];
};

function adminPermissions(admin: AdminData): string[] {
  return (admin as AdminWithPermissions).permissions ?? [];
}

async function sensitiveAdminRequest<T>(
  path: string,
  body: Record<string, unknown>
): Promise<ApiResponse<T>> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: path === "/admins" ? "POST" : "PATCH",
    credentials: "include",
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const error = (await response.json().catch(() => null)) as {
      detail?: string;
    } | null;
    throw new Error(
      error?.detail ?? `Request failed (${response.status})`
    );
  }

  return response.json();
}

export default function AdminsPage() {
  const router = useRouter();

  const [user, setUser] = useState<AuthUser | null>(null);
  const [admins, setAdmins] = useState<AdminData[]>([]);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [inviteEmail, setInviteEmail] = useState("");
  const [ownerPassword, setOwnerPassword] = useState("");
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
      await sensitiveAdminRequest<AdminData>("/admins", {
        username,
        password,
        owner_password: ownerPassword,
      });

      setUsername("");
      setPassword("");
      await loadAdmins();
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Gagal membuat ADMIN."
      );
    } finally {
      setOwnerPassword("");
      setSaving(false);
    }
  }

  async function submitInvite(e: FormEvent) {
    e.preventDefault();
    setError("");
    setSaving(true);

    try {
      await sensitiveAdminRequest<AdminData>("/admins/invites", {
        username,
        email: inviteEmail,
        owner_password: ownerPassword,
      });

      setUsername("");
      setInviteEmail("");
      await loadAdmins();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Gagal mengundang ADMIN."
      );
    } finally {
      setOwnerPassword("");
      setSaving(false);
    }
  }

  async function toggleAdmin(admin: AdminData) {
    setError("");

    if (!ownerPassword) {
      setError("Masukkan password OWNER saat ini untuk mengubah akses ADMIN.");
      return;
    }

    setSaving(true);
    try {
      await sensitiveAdminRequest<AdminData>(`/admins/${admin.id}`, {
        is_active: !admin.is_active,
        owner_password: ownerPassword,
      });
      await loadAdmins();
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Gagal mengubah ADMIN."
      );
    } finally {
      setOwnerPassword("");
      setSaving(false);
    }
  }

  async function updateAdminPermission(
    admin: AdminData,
    permission: string,
    enabled: boolean
  ) {
    setError("");

    if (!ownerPassword) {
      setError("Masukkan password OWNER saat ini untuk mengubah permission ADMIN.");
      return;
    }

    const nextPermissions = new Set(adminPermissions(admin));
    if (enabled) {
      nextPermissions.add(permission);
    } else {
      nextPermissions.delete(permission);
    }

    setSaving(true);
    try {
      await sensitiveAdminRequest<AdminData>(
        `/admins/${admin.id}/permissions`,
        {
          permissions: Array.from(nextPermissions).sort(),
          owner_password: ownerPassword,
        }
      );
      await loadAdmins();
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Gagal mengubah permission ADMIN."
      );
    } finally {
      setOwnerPassword("");
      setSaving(false);
    }
  }

  if (!user) {
    return <main className="loadingPage">Memuat admin...</main>;
  }

  return (
    <AppShell
      user={user}
      title="Admin Management"
      subtitle="Kelola akses OWNER dan ADMIN"
    >
      {error && <div className="errorBox">{error}</div>}

      <section className="card">
        <p className="eyebrow">SECURITY CONFIRMATION</p>
        <h2>Konfirmasi Aksi Sensitif</h2>
        <p>
          Masukkan password OWNER saat ini sebelum membuat, mengaktifkan,
          menonaktifkan, atau mengubah permission ADMIN. Password dikosongkan
          kembali setelah setiap aksi.
        </p>
        <label>Password OWNER saat ini</label>
        <input
          type="password"
          value={ownerPassword}
          onChange={(e) => setOwnerPassword(e.target.value)}
          autoComplete="current-password"
        />
      </section>

      <section className="grid">
        <section className="card">
          <p className="eyebrow">INVITE ADMIN</p>
          <h2>Undang Admin</h2>
          <p>
            ADMIN baru dibuat PENDING tanpa privilege, OWNER menyetujui
            undangan, lalu ADMIN verifikasi email dan set password sendiri
            untuk menjadi ACTIVE.
          </p>

          <form className="adminForm" onSubmit={submitInvite}>
            <label>Username ADMIN baru</label>
            <input
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
            />

            <label>Email ADMIN baru</label>
            <input
              type="email"
              value={inviteEmail}
              onChange={(e) => setInviteEmail(e.target.value)}
              autoComplete="email"
              required
            />

            <button disabled={saving || !ownerPassword}>
              {saving ? "Menyimpan..." : "Kirim Undangan ADMIN"}
            </button>
          </form>

          <form className="adminForm" onSubmit={submit}>
            <label>Username (langsung aktif — kompatibilitas DEV)</label>
            <input
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
            />

            <label>Password ADMIN baru</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              minLength={12}
              required
              autoComplete="new-password"
            />

            <button disabled={saving || !ownerPassword}>
              {saving ? "Menyimpan..." : "Buat ADMIN Langsung"}
            </button>
          </form>
        </section>

        <section className="card">
          <p className="eyebrow">ADMIN USERS</p>
          <h2>Daftar Admin</h2>

          <div className="moduleList">
            {admins.map((admin) => (
              <div className="moduleRow" key={admin.id}>
                <div>
                  <strong>{admin.username}</strong>
                  <span>
                    {admin.role} · {admin.is_active ? "Aktif" : "Nonaktif"}
                    {admin.admin_status && admin.admin_status !== "ACTIVE"
                      ? ` · ${admin.admin_status}`
                      : ""}
                    {admin.email ? ` · ${admin.email}` : ""}
                  </span>

                  {admin.role === "ADMIN" && (
                    <div
                      style={{
                        display: "flex",
                        flexWrap: "wrap",
                        gap: "8px 14px",
                        marginTop: "8px",
                      }}
                    >
                      {ADMIN_PERMISSIONS.map((option) => (
                        <label
                          key={option.value}
                          style={{
                            alignItems: "center",
                            display: "flex",
                            gap: "6px",
                            fontSize: "0.85rem",
                          }}
                        >
                          <input
                            type="checkbox"
                            checked={adminPermissions(admin).includes(
                              option.value
                            )}
                            disabled={saving}
                            onChange={(event) =>
                              void updateAdminPermission(
                                admin,
                                option.value,
                                event.target.checked
                              )
                            }
                          />
                          {option.label}
                        </label>
                      ))}
                    </div>
                  )}
                </div>

                {admin.role === "ADMIN" && (
                  <button
                    className="secondaryButton smallButton"
                    disabled={saving}
                    onClick={() => toggleAdmin(admin)}
                  >
                    {admin.is_active ? "Nonaktifkan" : "Aktifkan"}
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
