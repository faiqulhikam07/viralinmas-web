"use client";

import { FormEvent, use, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import { Select } from "@/components/select";
import { AuthUser, getMe } from "@/lib/api";
import {
  ManageCapability,
  ManagePlan,
  ManageProduct,
  assignCapabilityToPlan,
  changeCapabilityAssignment,
  changeOfferLifecycle,
  changePlanLifecycle,
  changeProductLifecycle,
  createManageOffer,
  createManagePlan,
  getManageProduct,
  listManageCapabilities,
  listManageProducts,
  updateManageOffer,
  updateManagePlan,
  updateManageProduct,
} from "@/lib/catalog-manage";

export default function AdminProductDetailPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = use(params);
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [product, setProduct] = useState<ManageProduct | null>(null);
  const [capabilities, setCapabilities] = useState<ManageCapability[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [editName, setEditName] = useState("");
  const [editDescription, setEditDescription] = useState("");
  const [planCode, setPlanCode] = useState("");
  const [planSlug, setPlanSlug] = useState("");
  const [planName, setPlanName] = useState("");
  const [planSort, setPlanSort] = useState("0");
  const [editingPlan, setEditingPlan] = useState<ManagePlan | null>(null);
  const [offerForms, setOfferForms] = useState<Record<number, { slug: string; name: string; type: string; duration: string }>>({});
  const [assignForms, setAssignForms] = useState<Record<number, string>>({});
  const [editingOfferId, setEditingOfferId] = useState<number | null>(null);
  const [editingOfferName, setEditingOfferName] = useState("");
  const [ownerPassword, setOwnerPassword] = useState("");

  const isOwner = user?.role === "OWNER";

  const loadAll = useCallback(async () => {
    const listed = await listManageProducts();
    const match = listed.data.find((item) => item.slug === slug);
    if (!match) {
      router.replace("/admin/products");
      return;
    }
    const detail = await getManageProduct(match.id);
    setProduct(detail.data);
    setEditName(detail.data.name);
    setEditDescription(detail.data.description ?? "");
    const caps = await listManageCapabilities();
    setCapabilities(caps.data);
  }, [slug, router]);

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
            setError(e instanceof Error ? e.message : "Gagal memuat product.");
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
  }, [router, loadAll]);

  function fail(e: unknown, fallback: string) {
    setError(e instanceof Error ? e.message : fallback);
  }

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
      fail(e, "Operasi gagal.");
    } finally {
      setOwnerPassword("");
      setBusy(false);
    }
  }

  async function submitProductEdit(e: FormEvent) {
    e.preventDefault();
    if (!product) return;
    await run(
      async (proof) => {
        await updateManageProduct(
          product.id,
          {
            name: editName.trim(),
            description: editDescription.trim() === "" ? null : editDescription.trim(),
          },
          proof,
        );
      },
      "Product diperbarui.",
    );
  }

  async function submitPlan(e: FormEvent) {
    e.preventDefault();
    if (!product) return;
    await run(
      async (proof) => {
        if (editingPlan) {
          await updateManagePlan(
            editingPlan.id,
            {
              name: planName.trim(),
              sort_order: Number(planSort),
            },
            proof,
          );
        } else {
          await createManagePlan(
            {
              product_id: product.id,
              code: planCode.trim(),
              slug: planSlug.trim(),
              name: planName.trim(),
              sort_order: Number(planSort),
            },
            proof,
          );
        }
        setPlanCode("");
        setPlanSlug("");
        setPlanName("");
        setPlanSort("0");
        setEditingPlan(null);
      },
      editingPlan ? "Plan diperbarui." : "Plan dibuat.",
    );
  }

  function startEditPlan(plan: ManagePlan) {
    setEditingPlan(plan);
    setPlanCode(plan.code);
    setPlanSlug(plan.slug);
    setPlanName(plan.name);
    setPlanSort(String(plan.sort_order));
  }

  async function submitOffer(planId: number) {
    const form = offerForms[planId] ?? { slug: "", name: "", type: "rental", duration: "" };
    await run(
      async (proof) => {
        await createManageOffer(
          {
            plan_id: planId,
            slug: form.slug.trim(),
            name: form.name.trim(),
            offer_type: form.type === "source" ? "source" : "rental",
            duration_days: form.duration.trim() === "" ? null : Number(form.duration),
          },
          proof,
        );
        setOfferForms((current) => ({ ...current, [planId]: { slug: "", name: "", type: "rental", duration: "" } }));
      },
      "Offer dibuat.",
    );
  }

  async function submitAssign(planId: number) {
    const capabilityId = Number(assignForms[planId] ?? "");
    if (!capabilityId) {
      setError("Pilih capability terlebih dahulu.");
      return;
    }
    await run(
      async (proof) => {
        await assignCapabilityToPlan(planId, { capability_id: capabilityId }, proof);
      },
      "Capability di-assign ke plan.",
    );
  }

  if (loading || !user) {
    return <main className="loadingPage">Memuat product...</main>;
  }

  if (!product) {
    return (
      <AppShell user={user} title="Product" subtitle="Detail product">
        <div className="errorBox" role="alert">
          {error || "Product tidak ditemukan."}{" "}
          <Link href="/admin/products" className="secondaryButton smallButton">
            Kembali
          </Link>
        </div>
      </AppShell>
    );
  }

  return (
    <AppShell
      user={user}
      title={product.name}
      subtitle={`/${product.slug} · ${product.is_active ? "Aktif" : "Nonaktif"}`}
    >
      {error && (
        <div className="errorBox" role="alert">
          {error}
        </div>
      )}
      {success && <div className="successBox">{success}</div>}

      <section className="card dashboardSection">
        <p className="eyebrow">PRODUCT INFO</p>
        <h2>{product.name}</h2>
        <div className="moduleList">
          <div className="moduleRow">
            <span>Slug (stabil)</span>
            <strong>/{product.slug}</strong>
          </div>
          <div className="moduleRow">
            <span>Status</span>
            <strong>{product.is_active ? "Aktif" : "Nonaktif"}</strong>
          </div>
          <div className="moduleRow">
            <span>Plans</span>
            <strong>{product.plans.length}</strong>
          </div>
        </div>

        {isOwner && (
          <>
            <form className="adminForm" onSubmit={submitProductEdit} style={{ marginTop: "14px" }}>
              <label>
                Nama
                <input
                  value={editName}
                  onChange={(e) => setEditName(e.target.value)}
                  maxLength={120}
                  required
                  disabled={busy}
                />
              </label>
              <label>
                Deskripsi
                <input
                  value={editDescription}
                  onChange={(e) => setEditDescription(e.target.value)}
                  disabled={busy}
                />
              </label>
              <label htmlFor="owner-password">Password OWNER saat ini</label>
              <input
                id="owner-password"
                type="password"
                value={ownerPassword}
                onChange={(e) => setOwnerPassword(e.target.value)}
                autoComplete="current-password"
                disabled={busy}
              />
              <button type="submit" disabled={busy || ownerPassword.length === 0}>
                Simpan Perubahan
              </button>
            </form>
            <div className="botActions" style={{ marginTop: "12px" }}>
              <button
                type="button"
                className="secondaryButton smallButton"
                disabled={busy || ownerPassword.length === 0}
                onClick={() =>
                  run(
                    async (proof) => {
                      await changeProductLifecycle(product.id, !product.is_active, proof);
                    },
                    product.is_active ? "Product dinonaktifkan." : "Product diaktifkan.",
                  )
                }
              >
                {product.is_active ? "Nonaktifkan Product" : "Aktifkan Product"}
              </button>
            </div>
          </>
        )}
      </section>

      {product.plans.map((plan) => (
        <section className="card dashboardSection" key={plan.id}>
          <p className="eyebrow">
            PLAN · {plan.code} · {plan.is_active ? "AKTIF" : "NONAKTIF"}
          </p>
          <h2>{plan.name}</h2>

          <div className="moduleList">
            <div className="moduleRow">
              <span>Slug / Sort</span>
              <strong>
                /{plan.slug} · {plan.sort_order}
              </strong>
            </div>
            {plan.offers.map((offer) => (
              <div className="moduleRow" key={offer.id}>
                <div>
                  <strong>{offer.name}</strong>
                  <span>
                    /{offer.slug} · {offer.offer_type}
                    {offer.duration_days ? ` · ${offer.duration_days} hari` : ""} ·{" "}
                    {offer.is_active ? "aktif" : "nonaktif"}
                  </span>
                </div>
                {isOwner && (
                  <div className="botActions">
                    <button
                      type="button"
                      className="secondaryButton smallButton"
                      disabled={busy}
                      onClick={() => {
                        setEditingOfferId(offer.id);
                        setEditingOfferName(offer.name);
                      }}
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
                            await changeOfferLifecycle(offer.id, !offer.is_active, proof);
                          },
                          "Status offer diubah.",
                        )
                      }
                    >
                      {offer.is_active ? "Nonaktifkan" : "Aktifkan"}
                    </button>
                  </div>
                )}
              </div>
            ))}
            {editingOfferId !== null && isOwner && (
              <form
                className="adminForm"
                style={{ marginTop: "10px" }}
                onSubmit={(e) => {
                  e.preventDefault();
                  const id = editingOfferId;
                  run(
                    async (proof) => {
                      await updateManageOffer(id, { name: editingOfferName.trim() }, proof);
                    },
                    "Offer diperbarui.",
                  ).finally(() => {
                    setEditingOfferId(null);
                    setEditingOfferName("");
                  });
                }}
              >
                <label>
                  Nama offer
                  <input
                    value={editingOfferName}
                    onChange={(e) => setEditingOfferName(e.target.value)}
                    maxLength={160}
                    required
                    disabled={busy}
                  />
                </label>
                <button type="submit" disabled={busy}>
                  Simpan Offer
                </button>
              </form>
            )}
            {plan.capabilities.map((cap) => (
              <div className="moduleRow" key={cap.id}>
                <div>
                  <strong>{cap.name}</strong>
                  <span>
                    {cap.key} · {cap.category} · {cap.availability} ·{" "}
                    {cap.is_customer_facing ? "customer-facing" : "internal"} ·{" "}
                    {cap.enabled ? "enabled" : "disabled"}
                  </span>
                </div>
                {isOwner && (
                  <div className="botActions">
                    <button
                      type="button"
                      className="secondaryButton smallButton"
                      disabled={busy || ownerPassword.length === 0}
                      onClick={() =>
                        run(
                          async (proof) => {
                            await changeCapabilityAssignment(plan.id, cap.id, !cap.enabled, proof);
                          },
                          "Assignment diubah.",
                        )
                      }
                    >
                      {cap.enabled ? "Disable" : "Enable"}
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>

          {isOwner && (
            <div className="botActions" style={{ marginTop: "12px" }}>
              <button
                type="button"
                className="secondaryButton smallButton"
                disabled={busy}
                onClick={() => startEditPlan(plan)}
              >
                Edit Plan
              </button>
              <button
                type="button"
                className="secondaryButton smallButton"
                disabled={busy || ownerPassword.length === 0}
                onClick={() =>
                  run(
                    async (proof) => {
                      await changePlanLifecycle(plan.id, !plan.is_active, proof);
                    },
                    "Status plan diubah.",
                  )
                }
              >
                {plan.is_active ? "Nonaktifkan Plan" : "Aktifkan Plan"}
              </button>
            </div>
          )}

          {isOwner && (
            <div style={{ marginTop: "14px" }}>
              <h3 style={{ fontSize: "0.875rem" }}>Tambah Offer</h3>
              <form
                className="adminForm"
                onSubmit={(e) => {
                  e.preventDefault();
                  submitOffer(plan.id);
                }}
              >
                <label>
                  Slug offer
                  <input
                    value={offerForms[plan.id]?.slug ?? ""}
                    onChange={(e) =>
                      setOfferForms((current) => ({
                        ...current,
                        [plan.id]: {
                          slug: e.target.value,
                          name: current[plan.id]?.name ?? "",
                          type: current[plan.id]?.type ?? "rental",
                          duration: current[plan.id]?.duration ?? "",
                        },
                      }))
                    }
                    maxLength={140}
                    required
                    disabled={busy}
                  />
                </label>
                <label>
                  Nama offer
                  <input
                    value={offerForms[plan.id]?.name ?? ""}
                    onChange={(e) =>
                      setOfferForms((current) => ({
                        ...current,
                        [plan.id]: {
                          slug: current[plan.id]?.slug ?? "",
                          name: e.target.value,
                          type: current[plan.id]?.type ?? "rental",
                          duration: current[plan.id]?.duration ?? "",
                        },
                      }))
                    }
                    maxLength={160}
                    required
                    disabled={busy}
                  />
                </label>
                <label>
                  Tipe
                  <Select
                    value={offerForms[plan.id]?.type ?? "rental"}
                    onChange={(v) =>
                      setOfferForms((current) => ({
                        ...current,
                        [plan.id]: {
                          slug: current[plan.id]?.slug ?? "",
                          name: current[plan.id]?.name ?? "",
                          type: v,
                          duration: current[plan.id]?.duration ?? "",
                        },
                      }))
                    }
                    options={[
                      { value: "rental", label: "Rental" },
                      { value: "source", label: "Source" },
                    ]}
                  />
                </label>
                <label>
                  Durasi hari (opsional)
                  <input
                    type="number"
                    min="1"
                    value={offerForms[plan.id]?.duration ?? ""}
                    onChange={(e) =>
                      setOfferForms((current) => ({
                        ...current,
                        [plan.id]: {
                          slug: current[plan.id]?.slug ?? "",
                          name: current[plan.id]?.name ?? "",
                          type: current[plan.id]?.type ?? "rental",
                          duration: e.target.value,
                        },
                      }))
                    }
                    disabled={busy}
                  />
                </label>
                <button type="submit" disabled={busy || ownerPassword.length === 0}>
                  Tambah Offer
                </button>
              </form>

              <h3 style={{ fontSize: "0.875rem", marginTop: "14px" }}>Assign Capability</h3>
              <form
                className="adminForm"
                onSubmit={(e) => {
                  e.preventDefault();
                  submitAssign(plan.id);
                }}
              >
                <Select
                  value={assignForms[plan.id] ?? ""}
                  onChange={(v) =>
                    setAssignForms((current) => ({ ...current, [plan.id]: v }))
                  }
                  options={[
                    { value: "", label: "-- Pilih capability --" },
                    ...capabilities.map((cap) => ({
                      value: String(cap.id),
                      label: `${cap.key} · ${cap.name}`,
                    })),
                  ]}
                />
                <button type="submit" disabled={busy || ownerPassword.length === 0}>
                  Assign
                </button>
              </form>
            </div>
          )}
        </section>
      ))}

      {isOwner && (
        <section className="card dashboardSection">
          <p className="eyebrow">{editingPlan ? "EDIT PLAN" : "CREATE PLAN"}</p>
          <h2>{editingPlan ? `Edit ${editingPlan.code}` : "Plan Baru"}</h2>
          <form className="adminForm" onSubmit={submitPlan}>
            {!editingPlan && (
              <>
                <label>
                  Code (stabil)
                  <input
                    value={planCode}
                    onChange={(e) => setPlanCode(e.target.value)}
                    placeholder="CONTOH: STARTER"
                    maxLength={50}
                    required
                    disabled={busy}
                  />
                </label>
                <label>
                  Slug (stabil)
                  <input
                    value={planSlug}
                    onChange={(e) => setPlanSlug(e.target.value)}
                    placeholder="contoh: starter"
                    maxLength={100}
                    required
                    disabled={busy}
                  />
                </label>
              </>
            )}
            <label>
              Nama
              <input
                value={planName}
                onChange={(e) => setPlanName(e.target.value)}
                maxLength={120}
                required
                disabled={busy}
              />
            </label>
            <label>
              Sort order
              <input
                type="number"
                min="0"
                value={planSort}
                onChange={(e) => setPlanSort(e.target.value)}
                disabled={busy}
              />
            </label>
            <label htmlFor="plan-owner-password">Password OWNER saat ini</label>
            <input
              id="plan-owner-password"
              type="password"
              value={ownerPassword}
              onChange={(e) => setOwnerPassword(e.target.value)}
              autoComplete="current-password"
              disabled={busy}
            />
            <button type="submit" disabled={busy || ownerPassword.length === 0}>
              {editingPlan ? "Simpan Plan" : "Buat Plan"}
            </button>
            {editingPlan && (
              <button
                type="button"
                className="secondaryButton"
                disabled={busy}
                onClick={() => {
                  setEditingPlan(null);
                  setPlanCode("");
                  setPlanSlug("");
                  setPlanName("");
                  setPlanSort("0");
                }}
              >
                Batal
              </button>
            )}
          </form>
        </section>
      )}

      <Link href="/admin/products" className="secondaryButton">
        Kembali ke Products
      </Link>
    </AppShell>
  );
}
