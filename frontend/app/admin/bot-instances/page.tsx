"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import { Select } from "@/components/select";
import { AuthUser, getMe } from "@/lib/api";
import { Customer, listCustomers } from "@/lib/customer";
import {
  BotInstance,
  BotInstanceOwnership,
  BotInstanceDefinition,
  BotInstanceRelease,
  CreateBotInstance,
  listBotInstances,
  createBotInstance,
  listBotInstanceDefinitions,
  listBotInstanceReleases,
} from "@/lib/bot-instances";

export default function BotInstancesPage() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [instances, setInstances] = useState<BotInstance[]>([]);
  const [definitions, setDefinitions] = useState<BotInstanceDefinition[]>([]);
  const [releases, setReleases] = useState<BotInstanceRelease[]>([]);
  const [customers, setCustomers] = useState<Customer[]>([]);

  const [instanceKey, setInstanceKey] = useState("");
  const [selectedDefinitionId, setSelectedDefinitionId] = useState("");
  const [selectedReleaseId, setSelectedReleaseId] = useState("");
  const [ownership, setOwnership] = useState<BotInstanceOwnership>("customer");
  const [selectedCustomerId, setSelectedCustomerId] = useState("");
  const [ownerPassword, setOwnerPassword] = useState("");

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const isOwner = user?.role === "OWNER";
  const showCustomerSelector = ownership === "customer";
  const busy = saving;

  async function loadAll() {
    try {
      const [inst, defs, custs] = await Promise.all([
        listBotInstances(),
        listBotInstanceDefinitions(),
        listCustomers(),
      ]);
      setInstances(inst.data);
      setDefinitions(defs.data);
      setCustomers(custs.data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Gagal memuat data.");
    }
  }

  async function loadReleases(definitionId: number) {
    try {
      const response = await listBotInstanceReleases(definitionId);
      setReleases(response.data);
      setSelectedReleaseId("");
    } catch {
      setReleases([]);
      setSelectedReleaseId("");
    }
  }

  useEffect(() => {
    let cancelled = false;

    async function bootstrap() {
      try {
        const me = await getMe();
        if (cancelled) return;
        setUser(me.data);
        try {
          await loadAll();
        } catch (e) {
          if (!cancelled) {
            setError(e instanceof Error ? e.message : "Gagal memuat data.");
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
  }, [router]);

  useEffect(() => {
    if (selectedDefinitionId) {
      loadReleases(Number(selectedDefinitionId));
    } else {
      setReleases([]);
      setSelectedReleaseId("");
    }
  }, [selectedDefinitionId]);

  async function submitCreate(e: FormEvent) {
    e.preventDefault();
    if (!instanceKey.trim()) {
      setError("Isi instance key.");
      return;
    }
    if (!selectedDefinitionId) {
      setError("Pilih bot definition.");
      return;
    }
    if (showCustomerSelector && !selectedCustomerId) {
      setError("Pilih customer.");
      return;
    }
    if (ownerPassword.length === 0) {
      setError("Password OWNER wajib diisi.");
      return;
    }
    setError("");

    setSuccess("");
    setSaving(true);

    try {
      const payload: CreateBotInstance = {
        instance_key: instanceKey.trim(),
        definition_id: Number(selectedDefinitionId),
        release_id: selectedReleaseId ? Number(selectedReleaseId) : null,
        ownership,
        customer_id: showCustomerSelector && selectedCustomerId
          ? Number(selectedCustomerId)
          : null,
        owner_password: ownerPassword,
      };
      await createBotInstance(payload);
      setInstanceKey("");
      setSelectedDefinitionId("");
      setSelectedReleaseId("");
      setOwnership("customer");
      setSelectedCustomerId("");
      await loadAll();
      setSuccess("Bot instance berhasil dibuat.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Gagal membuat bot instance.");
    } finally {
      setOwnerPassword("");
      setSaving(false);
    }
  }

  function formatDate(value: string | null): string {
    if (!value) return "-";
    return new Date(value).toLocaleString("id-ID");
  }

  function getOwnershipLabel(ownership: BotInstanceOwnership): string {
    return ownership === "customer" ? "Customer" : "Internal";
  }

  function getOwnershipBadge(ownership: BotInstanceOwnership): "green" | "blue" | "amber" | "purple" {
    return ownership === "customer" ? "blue" : "amber";
  }

  if (loading || !user) {
    return <main className="loadingPage">Memuat bot instances...</main>;
  }

  return (
    <AppShell
      user={user}
      title="Bot Instances"
      subtitle="Metadata instance terkelola untuk rental dan internal"
    >
      {error && (
        <div className="errorBox" role="alert">
          {error}
        </div>
      )}
      {success && <div className="successBox">{success}</div>}

      <div className="infoBox">
        <strong>Control Plane Only:</strong> Halaman ini mengelola metadata instance di control plane.
        Provisioning runtime, token, health check, dan konfigurasi secret tidak dilakukan di sini.
      </div>

      <section className="card dashboardSection">
        <p className="eyebrow">BOT INSTANCES</p>
        <h2>Daftar Instance ({instances.length})</h2>

        <div className="moduleList">
          {instances.length === 0 && (
            <div className="moduleRow">
              <span className="muted">Belum ada bot instance.</span>
            </div>
          )}
            {instances.map((inst) => (
              <div className="moduleRow" key={inst.id}>
                <div>
                  <strong>
                    {inst.instance_key} · {inst.definition_key}
                    {inst.release_version && ` @ ${inst.release_version}`}
                  </strong>
                  <span>
                    {inst.ownership === "customer"
                      ? inst.customer_telegram_username
                        ? `@${inst.customer_telegram_username}`
                        : `Telegram ${inst.customer_telegram_user_id}`
                      : "Internal (tanpa customer)"}
                  </span>
                  <span className="muted">
                    {inst.rental_entitlement_reference
                      ? `Rental: ${inst.rental_entitlement_reference}`
                      : "Standalone"}
                    {" · "}
                    Dibuat: {formatDate(inst.created_at)} · Diupdate: {formatDate(inst.updated_at)}
                  </span>
                </div>
                <div className="botActions">
                  <span className={`pill ${inst.is_active ? "online" : "offline"}`}>
                    {inst.is_active ? "Aktif" : "Nonaktif"}
                  </span>
                  <span
                    className={`menuBadge ${getOwnershipBadge(inst.ownership)}`}
                  >
                    {getOwnershipLabel(inst.ownership)}
                  </span>
                  <Link
                    href={`/admin/bot-instances/${inst.id}`}
                    className="secondaryButton smallButton"
                  >
                    Detail
                  </Link>
                </div>
              </div>
            ))}
        </div>
      </section>

      {isOwner && (
        <section className="card dashboardSection">
          <p className="eyebrow">CREATE BOT INSTANCE</p>
          <h2>Instance Baru</h2>
          <form className="adminForm" onSubmit={submitCreate}>
            <label>
              Instance Key <span className="required">*</span>
              <input
                value={instanceKey}
                onChange={(e) => setInstanceKey(e.target.value)}
                placeholder="contoh: customer-42-payment"
                maxLength={100}
                required
                disabled={busy}
              />
            </label>

            <label>
              Bot Definition <span className="required">*</span>
              <Select
                value={selectedDefinitionId}
                onChange={setSelectedDefinitionId}
                options={[
                  { value: "", label: "-- Pilih definition --", disabled: true },
                  ...definitions.map((d) => ({
                    value: String(d.id),
                    label: `${d.key} (${d.product_name})${d.current_release ? ` · current: ${d.current_release.version}` : ""}`,
                    disabled: !d.is_active,
                  })),
                ]}
                placeholder="Pilih definition..."
                disabled={busy}
              />
            </label>

            <label>
              Release (opsional)
              <Select
                value={selectedReleaseId}
                onChange={setSelectedReleaseId}
                options={[
                  { value: "", label: "-- Tidak dipin (opsional) --", disabled: true },
                  ...releases.map((r) => ({
                    value: String(r.id),
                    label: `${r.version}${r.is_current ? " (current)" : ""}${r.is_active ? "" : " (inactive)"}`,
                    disabled: !r.is_active,
                  })),
                ]}
                placeholder="Tidak dipin ke release"
                disabled={busy || !selectedDefinitionId || releases.length === 0}
              />
            </label>

            <label>
              Ownership <span className="required">*</span>
              <Select
                value={ownership}
                onChange={(value) => {
                  setOwnership(value as BotInstanceOwnership);
                  if (value === "internal") setSelectedCustomerId("");
                }}
                options={[
                  { value: "customer", label: "Customer (rental)" },
                  { value: "internal", label: "Internal (platform)" },
                ]}
                placeholder="Pilih ownership..."
                disabled={busy}
              />
            </label>

            {showCustomerSelector && (
              <label>
                Customer <span className="required">*</span>
                <Select
                  value={selectedCustomerId}
                  onChange={setSelectedCustomerId}
                  options={[
                    { value: "", label: "-- Pilih customer --", disabled: true },
                    ...customers.map((c) => ({
                      value: String(c.id),
                      label: c.telegram_username
                        ? `@${c.telegram_username}`
                        : `ID ${c.telegram_user_id}`,
                    })),
                  ]}
                  placeholder="Pilih customer..."
                  disabled={busy}
                />
              </label>
            )}

            <label>Password OWNER saat ini</label>
            <input
              type="password"
              value={ownerPassword}
              onChange={(e) => setOwnerPassword(e.target.value)}
              autoComplete="current-password"
              disabled={busy}
            />

            <button type="submit" disabled={busy || ownerPassword.length === 0}>
              {saving ? "Menyimpan..." : "Buat Instance"}
            </button>
          </form>
        </section>
      )}
    </AppShell>
  );
}
