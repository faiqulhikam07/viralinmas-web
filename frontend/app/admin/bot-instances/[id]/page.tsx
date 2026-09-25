"use client";

import Link from "next/link";
import { use, useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import { AuthUser, getMe } from "@/lib/api";
import {
  assignBotInstanceRelease,
  BotInstance,
  BotInstanceRelease,
  BotInstanceReleaseHistory,
  changeBotInstanceLifecycle,
  getBotInstance,
  listBotInstanceReleaseHistory,
  listBotInstanceReleases,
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
  const [releases, setReleases] = useState<BotInstanceRelease[]>([]);
  const [history, setHistory] = useState<BotInstanceReleaseHistory[]>([]);
  const [selectedReleaseId, setSelectedReleaseId] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const isOwner = user?.role === "OWNER";

  const loadInstance = useCallback(async () => {
    const response = await getBotInstance(Number(id));
    setInstance(response.data);
    setSelectedReleaseId(response.data.release_id?.toString() ?? "");
    const [releaseResponse, historyResponse] = await Promise.all([
      listBotInstanceReleases(response.data.definition_id),
      listBotInstanceReleaseHistory(response.data.id),
    ]);
    setReleases(releaseResponse.data);
    setHistory(historyResponse.data);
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
    setError("");
    setSuccess("");
    setBusy(true);
    try {
      await changeBotInstanceLifecycle(instance.id, !instance.is_active);
      await loadInstance();
      setSuccess(
        instance.is_active
          ? "Bot instance dinonaktifkan."
          : "Bot instance diaktifkan.",
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Gagal mengubah lifecycle.");
    } finally {
      setBusy(false);
    }
  }

  async function assignRelease() {
    if (!instance || !isOwner || !selectedReleaseId) return;
    const target = releases.find(
      (release) => release.id === Number(selectedReleaseId),
    );
    if (!target) return;
    if (
      !window.confirm(
        `Pilih release ${target.version} untuk ${instance.instance_key}? ` +
          "Ini hanya mengubah metadata control plane dan tidak menjalankan deployment.",
      )
    ) {
      return;
    }
    setError("");
    setSuccess("");
    setBusy(true);
    try {
      const response = await assignBotInstanceRelease(instance.id, target.id);
      await loadInstance();
      setSuccess(
        response.data.changed
          ? `Selected release diubah ke ${response.data.release_version}.`
          : "Selected release tidak berubah.",
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Gagal memilih release.");
    } finally {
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
              <span>Selected release</span>
              <strong>
                {instance.release_id
                  ? `${instance.release_version ?? "Tanpa versi"} (#${instance.release_id})`
                  : "Tidak dipin ke release"}
              </strong>
            </div>
            <div className="moduleRow">
              <span>Definition current release</span>
              <strong>
                {instance.current_release_id
                  ? `${instance.current_release_version ?? "Tanpa versi"} (#${instance.current_release_id})`
                  : "Belum ditetapkan"}
              </strong>
            </div>
            <div className="moduleRow">
              <span>Release alignment</span>
              <span
                className={`pill ${
                  instance.release_state === "CURRENT" ? "online" : "offline"
                }`}
              >
                {instance.release_state}
              </span>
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
            <div style={{ marginTop: "12px" }}>
              <label className="fieldLabel" htmlFor="selected-release">
                Pilih active release
              </label>
              <div className="botActions">
                <select
                  id="selected-release"
                  value={selectedReleaseId}
                  disabled={busy}
                  onChange={(event) => setSelectedReleaseId(event.target.value)}
                >
                  <option value="">Pilih release</option>
                  {releases.map((release) => (
                    <option
                      key={release.id}
                      value={release.id}
                      disabled={!release.is_active}
                    >
                      {release.version}
                      {release.is_current ? " — current" : ""}
                      {!release.is_active ? " — inactive" : ""}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  className="primaryButton"
                  disabled={busy || !selectedReleaseId}
                  onClick={assignRelease}
                >
                  {busy ? "Memproses..." : "Simpan Selected Release"}
                </button>
              </div>
              <p className="muted">
                Perubahan ini tidak menjalankan, memasang, atau men-deploy runtime bot.
              </p>
              <div className="botActions">
              <button
                type="button"
                className={instance.is_active ? "dangerButton" : "secondaryButton"}
                disabled={busy}
                onClick={toggleLifecycle}
              >
                {busy
                  ? "Memproses..."
                  : instance.is_active
                    ? "Nonaktifkan Instance"
                    : "Aktifkan Instance"}
              </button>
              </div>
            </div>
          ) : (
            <p className="muted" style={{ marginTop: "12px" }}>
              ADMIN memiliki akses baca. Perubahan lifecycle hanya dapat dilakukan OWNER.
            </p>
          )}
        </section>
      )}

      {instance && (
        <section className="card dashboardSection">
          <p className="eyebrow">RELEASE HISTORY</p>
          <h2>Selected release transitions</h2>
          {history.length === 0 ? (
            <p className="muted">Belum ada release transition.</p>
          ) : (
            <div className="moduleList">
              {history.map((event) => (
                <div className="moduleRow" key={event.id}>
                  <span>{dateTime(event.created_at)}</span>
                  <strong>
                    {event.from_release_version ?? "Unassigned"} →{" "}
                    {event.to_release_version ?? "Unassigned"}
                  </strong>
                </div>
              ))}
            </div>
          )}
          <p className="muted">
            Riwayat ini mencatat pilihan metadata control plane, bukan hasil deployment.
          </p>
        </section>
      )}

      <Link href="/admin/bot-instances" className="secondaryButton">
        Kembali ke Bot Instances
      </Link>
    </AppShell>
  );
}
