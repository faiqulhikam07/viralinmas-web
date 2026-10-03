"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import { Select } from "@/components/select";
import { AuthUser, getMe } from "@/lib/api";
import {
  ManageCapability,
  ManagePlan,
  ManageProduct,
  assignCapabilityToPlan,
  changeCapabilityLifecycle,
  createManageCapability,
  listManageCapabilities,
  listManagePlans,
  listManageProducts,
  updateManageCapability,
} from "@/lib/catalog-manage";

export default function AdminPlansPage() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [products, setProducts] = useState<ManageProduct[]>([]);
  const [plansByProduct, setPlansByProduct] = useState<Record<number, ManagePlan[]>>({});
  const [capabilities, setCapabilities] = useState<ManageCapability[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [capKey, setCapKey] = useState("");
  const [capName, setCapName] = useState("");
  const [capCategory, setCapCategory] = useState("");
  const [capAvailability, setCapAvailability] = useState("available");
  const [capFacing, setCapFacing] = useState("yes");
  const [editingCap, setEditingCap] = useState<ManageCapability | null>(null);

  const [assignPlan, setAssignPlan] = useState("");
  const [assignCap, setAssignCap] = useState("");
  const [ownerPassword, setOwnerPassword] = useState("");

  const isOwner = user?.role === "OWNER";

  async function loadAll() {
    const [listed, caps] = await Promise.all([
      listManageProducts(),
      listManageCapabilities(),
    ]);
    setProducts(listed.data);
    setCapabilities(caps.data);
    const entries = await Promise.all(
      listed.data.map(async (product) => {
        const plans = await listManagePlans(product.id);
        return [product.id, plans.data] as const;
      }),
    );
    setPlansByProduct(Object.fromEntries(entries));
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
            setError(e instanceof Error ? e.message : "Gagal memuat plans.");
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

  async function run(action: (proof: string) => Promise<void>, okMessage: string) {
    if (ownerPassword.length === 0) {
      setError("Password OWNER wajib diisi.");
      return;
    }
    const proof = ownerPassword;
    setError("");
    setSuccess("");
    setBusy(true);
    try {
      await action(proof);
      await loadAll();
      setSuccess(okMessage);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Operasi gagal.");
    } finally {
      setOwnerPassword("");
      setBusy(false);
    }
  }

  async function submitCapability(e: FormEvent) {
    e.preventDefault();
    await run(
      async (proof) => {
        if (editingCap) {
          await updateManageCapability(
            editingCap.id,
            {
              name: capName.trim(),
              category: capCategory.trim(),
              availability: capAvailability as "available" | "planned" | "internal",
              is_customer_facing: capFacing === "yes",
            },
            proof,
          );
        } else {
          await createManageCapability(
            {
              key: capKey.trim(),
              name: capName.trim(),
              category: capCategory.trim(),
              availability: capAvailability as "available" | "planned" | "internal",
              is_customer_facing: capFacing === "yes",
            },
            proof,
          );
        }
        setCapKey("");
        setCapName("");
        setCapCategory("");
        setCapAvailability("available");
        setCapFacing("yes");
        setEditingCap(null);
      },
      editingCap ? "Capability diperbarui." : "Capability dibuat.",
    );
  }

  function startEditCapability(cap: ManageCapability) {
    setEditingCap(cap);
    setCapKey(cap.key);
    setCapName(cap.name);
    setCapCategory(cap.category);
    setCapAvailability(cap.availability);
    setCapFacing(cap.is_customer_facing ? "yes" : "no");
  }

  async function submitAssign(e: FormEvent) {
    e.preventDefault();
    const planId = Number(assignPlan);
    const capabilityId = Number(assignCap);
    if (!planId || !capabilityId) {
      setError("Pilih plan dan capability terlebih dahulu.");
      return;
    }
    await run(
      async (proof) => {
        await assignCapabilityToPlan(planId, { capability_id: capabilityId }, proof);
        setAssignPlan("");
        setAssignCap("");
      },
      "Capability di-assign ke plan.",
    );
  }

  if (loading || !user) {
    return <main className="loadingPage">Memuat plans...</main>;
  }

  const planOptions: { planId: number; label: string }[] = [];
  for (const product of products) {
    for (const plan of plansByProduct[product.id] ?? []) {
      planOptions.push({
        planId: plan.id,
        label: `${product.slug} / ${plan.code} — ${plan.name}`,
      });
    }
  }

  return (
    <AppShell
      user={user}
      title="Plans & Capabilities"
      subtitle="Manajemen plan global dan registry capability"
    >
      {error && (
        <div className="errorBox" role="alert">
          {error}
        </div>
      )}
      {success && <div className="successBox">{success}</div>}

      <section className="card dashboardSection">
        <p className="eyebrow">ALL PLANS</p>
        <h2>Plans per Product</h2>
        <div className="moduleList">
          {planOptions.length === 0 && (
            <div className="moduleRow">
              <span className="muted">Belum ada plan.</span>
            </div>
          )}
          {products.map((product) =>
            (plansByProduct[product.id] ?? []).map((plan) => (
              <div className="moduleRow" key={plan.id}>
                <div>
                  <strong>
                    {product.slug} / {plan.code}
                  </strong>
                  <span>
                    {plan.name} · sort {plan.sort_order} · {plan.offers.length}{" "}
                    offers · {plan.capabilities.length} capabilities ·{" "}
                    {plan.is_active ? "aktif" : "nonaktif"}
                  </span>
                </div>
                <div className="botActions">
                  <Link
                    href={`/admin/products/${encodeURIComponent(product.slug)}`}
                    className="secondaryButton smallButton"
                  >
                    Kelola
                  </Link>
                </div>
              </div>
            )),
          )}
        </div>
      </section>

      <section className="card dashboardSection">
        <p className="eyebrow">CAPABILITY REGISTRY</p>
        <h2>Semua Capability ({capabilities.length})</h2>
        <div className="moduleList">
          {capabilities.length === 0 && (
            <div className="moduleRow">
              <span className="muted">Belum ada capability.</span>
            </div>
          )}
          {capabilities.map((cap) => (
            <div className="moduleRow" key={cap.id}>
              <div>
                <strong>{cap.name}</strong>
                <span>
                  {cap.key} · {cap.category} · {cap.availability} ·{" "}
                  {cap.is_customer_facing ? "customer-facing" : "internal"} ·{" "}
                  {cap.is_active ? "aktif" : "nonaktif"}
                </span>
              </div>
              {isOwner && (
                <div className="botActions">
                  <button
                    type="button"
                    className="secondaryButton smallButton"
                    disabled={busy}
                    onClick={() => startEditCapability(cap)}
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    className="secondaryButton smallButton"
                    disabled={busy || ownerPassword.length === 0}
                    onClick={() =>
                      run(
                        async (proof) => {
                          await changeCapabilityLifecycle(cap.id, !cap.is_active, proof);
                        },
                        "Status capability diubah.",
                      )
                    }
                  >
                    {cap.is_active ? "Nonaktifkan" : "Aktifkan"}
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>

        {isOwner && (
          <form className="adminForm" onSubmit={submitCapability} style={{ marginTop: "14px" }}>
            <p className="eyebrow">{editingCap ? "EDIT CAPABILITY" : "CREATE CAPABILITY"}</p>
            {!editingCap && (
              <label>
                Key (stabil)
                <input
                  value={capKey}
                  onChange={(e) => setCapKey(e.target.value)}
                  placeholder="contoh: auto_invite"
                  maxLength={100}
                  required
                  disabled={busy}
                />
              </label>
            )}
            <label>
              Nama
              <input
                value={capName}
                onChange={(e) => setCapName(e.target.value)}
                maxLength={160}
                required
                disabled={busy}
              />
            </label>
            <label>
              Kategori
              <input
                value={capCategory}
                onChange={(e) => setCapCategory(e.target.value)}
                maxLength={80}
                required
                disabled={busy}
              />
            </label>
            <label>
              Availability
              <Select
                value={capAvailability}
                onChange={setCapAvailability}
                options={[
                  { value: "available", label: "Available" },
                  { value: "planned", label: "Planned" },
                  { value: "internal", label: "Internal" },
                ]}
              />
            </label>
            <label>
              Customer-facing
              <Select
                value={capFacing}
                onChange={setCapFacing}
                options={[
                  { value: "yes", label: "Ya — tampil di publik" },
                  { value: "no", label: "Tidak — internal saja" },
                ]}
              />
            </label>
            <label htmlFor="cap-owner-password">Password OWNER saat ini</label>
            <input
              id="cap-owner-password"
              type="password"
              value={ownerPassword}
              onChange={(e) => setOwnerPassword(e.target.value)}
              autoComplete="current-password"
              disabled={busy}
            />
            <button type="submit" disabled={busy || ownerPassword.length === 0}>
              {editingCap ? "Simpan Capability" : "Buat Capability"}
            </button>
            {editingCap && (
              <button
                type="button"
                className="secondaryButton"
                disabled={busy}
                onClick={() => {
                  setEditingCap(null);
                  setCapKey("");
                  setCapName("");
                  setCapCategory("");
                  setCapAvailability("available");
                  setCapFacing("yes");
                }}
              >
                Batal
              </button>
            )}
          </form>
        )}
      </section>

      {isOwner && (
        <section className="card dashboardSection">
          <p className="eyebrow">ASSIGN CAPABILITY</p>
          <h2>Assign ke Plan</h2>
          <form className="adminForm" onSubmit={submitAssign}>
            <label>
              Plan
              <Select
                value={assignPlan}
                onChange={setAssignPlan}
                options={[
                  { value: "", label: "-- Pilih plan --" },
                  ...planOptions.map((option) => ({
                    value: String(option.planId),
                    label: option.label,
                  })),
                ]}
              />
            </label>
            <label>
              Capability
              <Select
                value={assignCap}
                onChange={setAssignCap}
                options={[
                  { value: "", label: "-- Pilih capability --" },
                  ...capabilities.map((cap) => ({
                    value: String(cap.id),
                    label: `${cap.key} · ${cap.name}`,
                  })),
                ]}
              />
            </label>
            <label htmlFor="assign-owner-password">Password OWNER saat ini</label>
            <input
              id="assign-owner-password"
              type="password"
              value={ownerPassword}
              onChange={(e) => setOwnerPassword(e.target.value)}
              autoComplete="current-password"
              disabled={busy}
            />
            <button type="submit" disabled={busy || ownerPassword.length === 0}>
              Assign
            </button>
          </form>
          <p className="fieldHint" style={{ marginTop: "10px" }}>
            Assign bersifat idempotent: capability yang sudah ter-assign tidak
            diduplikasi. Toggle enable/disable per plan tersedia di halaman
            detail product.
          </p>
        </section>
      )}
    </AppShell>
  );
}
