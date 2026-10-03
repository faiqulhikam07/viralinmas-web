"use client";

import Link from "next/link";
import { use, useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import { AuthUser, getMe } from "@/lib/api";
import {
  BotInstance,
  changeBotInstanceLifecycle,
  getBotInstance,
} from "@/lib/bot-instances";

function dateTime(value: string | null): string {
  if (!value) return "-";
  return new Date(value).toLocaleString("id-ID");
}

export default function BotInstanceDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [instance, setInstance] = useState<BotInstance | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [ownerPassword, setOwnerPassword] = useState("");

  const isOwner = user?.role === "OWNER";

  const loadInstance = useCallback(async () => {
    const response = await getBotInstance(Number(id));
    setInstance(response.data);
  }, [id]);

  useEffect(() => {
    let cancelled = false;

    async function bootstrap() {
      try {
        const me = await getMe();
        if (cancelled) return;
        setUser(me.data);
        try {
          await loadInstance();
        } catch (e) {
          if (!cancelled) {
            setError(e instanceof Error ? e.message : "Gagal memuat bot instance.");
          }
        }
      } catch {
        router.replace("/login");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    bootstrap();
    return () => {
      cancelled = true;
    };
  }, [router, loadInstance]);

  async function toggleLifecycle() {
    if (!instance || !isOwner) return;
    if (ownerPassword.length === 0) {
      setError("Password OWNER wajib diisi.");
      return;
    }
    setError("");
    setSuccess("");
    setBusy(true);
    try {
      await changeBotInstanceLifecycle(
        instance.id,
        !instance.is_active,
        ownerPassword,
      );
      await loadInstance();
      setSuccess(
        instance.is_active
          ? "Bot instance dinonaktifkan."
          : "Bot instance diaktifkan.",
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Gagal mengubah lifecycle.");
    } finally {
      setOwnerPassword("");
      setBusy(false);
    }
  }

  if (loading || !user) {
    return <main className="loadingPage">Memuat bot instance...</main>;
  }

  return (
    <AppShell
      user={user}
      title="Bot Instance Detail"
      subtitle="Metadata control plane bot instance"
    >
      {error && (
        <div className="errorBox" role="alert">
          {error}{" "}
          <Link href="/admin/bot-instances" className="secondaryButton smallButton">
            Kembali
          </Link>
        </div>
      )}
      {success && <div className="successBox">{success}</div>}

      <div className="infoBox">
        <strong>Control Plane Only:</strong> Halaman ini tidak menunjukkan atau mengendalikan
        proses runtime, token, secret, health, maupun status deployment.
      </div>

          {instance && (
        <section className="card dashboardSection">
          <p className="eyebrow">INSTANCE #{instance.id}</p>
          <h2>{instance.instance_key}</h2>
          <div className="moduleList">
            <div className="moduleRow">
              <span>Status lifecycle</span>
              <span className={`pill ${instance.is_active ? "online" : "offline"}`}>
                {instance.is_active ? "Aktif" : "Nonaktif"}
              </span>
            </div>
            <div className="moduleRow">
              <span>Ownership</span>
              <strong>{instance.ownership === "customer" ? "Customer" : "Internal"}</strong>
            </div>
            {instance.rental_entitlement_id && (
              <>
                <div className="moduleRow">
                  <span>Type</span>
                  <strong>Rental-backed</strong>
                </div>
                <div className="moduleRow">
                  <span>RentalEntitlement</span>
                  <strong>
                    {instance.rental_entitlement_reference ?? `#${instance.rental_entitlement_id}`}
                  </strong>
                </div>
                <div className="moduleRow">
                  <span>Entitlement Starts</span>
                  <strong>{dateTime(instance.rental_entitlement_starts_at)}</strong>
                </div>
                <div className="moduleRow">
                  <span>Entitlement Expires</span>
                  <strong>{dateTime(instance.rental_entitlement_expires_at)}</strong>
                </div>
                <div className="moduleRow">
                  <span>Effective Status</span>
                  <strong>
                    {instance.rental_entitlement_effective_status ?? "-"}
                  </strong>
                </div>
              </>
            )}
            {!instance.rental_entitlement_id && (
              <div className="moduleRow">
                <span>Type</span>
                <strong>Standalone/Internal</strong>
              </div>
            )}
            <div className="moduleRow">
              <span>Customer</span>
              <strong>
                {instance.ownership === "internal"
                  ? "Tidak ada"
                  : instance.customer_telegram_username
                    ? `@${instance.customer_telegram_username}`
                    : `Telegram ${instance.customer_telegram_user_id}`}
              </strong>
            </div>
            {instance.customer_id && (
              <div className="moduleRow">
                <span>Customer ID</span>
                <strong>
                  <Link href={`/admin/customers/${instance.customer_id}`}>
                    #{instance.customer_id}
                  </Link>
                </strong>
              </div>
            )}
            <div className="moduleRow">
              <span>Definition</span>
              <strong>
                {instance.definition_key} (#{instance.definition_id})
              </strong>
            </div>
            <div className="moduleRow">
              <span>Release</span>
              <strong>
                {instance.release_id
                  ? `${instance.release_version ?? "Tanpa versi"} (#${instance.release_id})`
                  : "Tidak dipin ke release"}
              </strong>
            </div>
            <div className="moduleRow">
              <span>Dibuat</span>
              <strong>{dateTime(instance.created_at)}</strong>
            </div>
            <div className="moduleRow">
              <span>Diupdate</span>
              <strong>{dateTime(instance.updated_at)}</strong>
            </div>
          </div>

          {isOwner ? (
            <>
              <div style={{ marginTop: "12px" }}>
                <label>Password OWNER saat ini</label>
                <input
                  type="password"
                  value={ownerPassword}
                  onChange={(e) => setOwnerPassword(e.target.value)}
                  autoComplete="current-password"
                  disabled={busy}
                />
              </div>
              <div className="botActions" style={{ marginTop: "12px" }}>
                <button
                  type="button"
                  className={instance.is_active ? "dangerButton" : "secondaryButton"}
                  disabled={busy || ownerPassword.length === 0}
                  onClick={toggleLifecycle}
                >
                  {busy
                    ? "Memproses..."
                    : instance.is_active
                      ? "Nonaktifkan Instance"
                      : "Aktifkan Instance"}
                </button>
              </div>
            </>
          ) : (
            <p className="muted" style={{ marginTop: "12px" }}>
              ADMIN memiliki akses baca. Perubahan lifecycle hanya dapat dilakukan OWNER.
            </p>
          )}
        </section>
      )}

      <Link href="/admin/bot-instances" className="secondaryButton">
        Kembali ke Bot Instances
      </Link>
    </AppShell>
  );
}
