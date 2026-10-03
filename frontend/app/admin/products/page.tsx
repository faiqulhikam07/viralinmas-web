"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import { AuthUser, getMe } from "@/lib/api";
import {
  ManageProduct,
  changeProductLifecycle,
  createManageProduct,
  listManageProducts,
} from "@/lib/catalog-manage";

export default function AdminProductsPage() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [products, setProducts] = useState<ManageProduct[]>([]);
  const [slug, setSlug] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [ownerPassword, setOwnerPassword] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [pendingLifecycle, setPendingLifecycle] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const isOwner = user?.role === "OWNER";
  const busy = saving || pendingLifecycle !== "";

  async function loadProducts() {
    const response = await listManageProducts();
    setProducts(response.data);
  }

  useEffect(() => {
    let cancelled = false;

    async function bootstrap() {
      try {
        const me = await getMe();
        if (cancelled) return;
        setUser(me.data);
        try {
          await loadProducts();
        } catch (e) {
          if (!cancelled) {
            setError(e instanceof Error ? e.message : "Gagal memuat products.");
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

  function requireOwnerPassword(): string {
    if (ownerPassword.length === 0) {
      setError("Password OWNER wajib diisi.");
      return "";
    }
    return ownerPassword;
  }

  async function submitCreate(e: FormEvent) {
    e.preventDefault();
    const proof = requireOwnerPassword();
    if (!proof) return;
    setError("");
    setSuccess("");
    setSaving(true);
    try {
      await createManageProduct(
        {
          slug: slug.trim(),
          name: name.trim(),
          description: description.trim() === "" ? null : description.trim(),
        },
        proof,
      );
      setSlug("");
      setName("");
      setDescription("");
      await loadProducts();
      setSuccess("Product berhasil dibuat.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Gagal membuat product.");
    } finally {
      setOwnerPassword("");
      setSaving(false);
    }
  }

  async function toggleActive(product: ManageProduct) {
    const proof = requireOwnerPassword();
    if (!proof) return;
    setError("");
    setSuccess("");
    setPendingLifecycle(String(product.id));
    try {
      await changeProductLifecycle(product.id, !product.is_active, proof);
      await loadProducts();
      setSuccess(
        product.is_active
          ? `Product ${product.slug} dinonaktifkan.`
          : `Product ${product.slug} diaktifkan kembali.`,
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Gagal mengubah status product.");
    } finally {
      setOwnerPassword("");
      setPendingLifecycle("");
    }
  }

  if (loading || !user) {
    return <main className="loadingPage">Memuat katalog...</main>;
  }

  return (
    <AppShell
      user={user}
      title="Products"
      subtitle="Kelola katalog product VIRALINMAS"
    >
      {error && (
        <div className="errorBox" role="alert">
          {error}
        </div>
      )}
      {success && <div className="successBox">{success}</div>}

      <section className="card dashboardSection">
        <p className="eyebrow">PRODUCT LIST</p>
        <h2>Semua Product ({products.length})</h2>

        <div className="moduleList">
          {products.length === 0 && (
            <div className="moduleRow">
              <span className="muted">Belum ada product.</span>
            </div>
          )}
          {products.map((product) => (
            <div className="moduleRow" key={product.id}>
              <div>
                <strong>{product.name}</strong>
                <span>
                  /{product.slug} · {product.description ?? "Tanpa deskripsi"}
                </span>
              </div>
              <div className="botActions">
                <span className={`pill ${product.is_active ? "online" : "offline"}`}>
                  {product.is_active ? "Aktif" : "Nonaktif"}
                </span>
                <Link
                  href={`/admin/products/${encodeURIComponent(product.slug)}`}
                  className="secondaryButton smallButton"
                >
                  Kelola
                </Link>
                {isOwner && (
                  <button
                    type="button"
                    className="secondaryButton smallButton"
                    disabled={busy}
                    onClick={() => toggleActive(product)}
                  >
                    {pendingLifecycle === String(product.id)
                      ? "Memproses..."
                      : product.is_active
                        ? "Nonaktifkan"
                        : "Aktifkan"}
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </section>

      {isOwner && (
        <section className="card dashboardSection">
          <p className="eyebrow">CREATE PRODUCT</p>
          <h2>Product Baru</h2>
          <form className="adminForm" onSubmit={submitCreate}>
            <label>
              Slug (stabil, tidak dapat diubah)
              <input
                value={slug}
                onChange={(e) => setSlug(e.target.value)}
                placeholder="contoh: media-bot"
                maxLength={100}
                required
              />
            </label>
            <label>
              Nama
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Nama product"
                maxLength={120}
                required
              />
            </label>
            <label>
              Deskripsi (opsional)
              <input
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Deskripsi singkat product"
              />
            </label>
            <label htmlFor="owner-password">Password OWNER saat ini</label>
            <input
              id="owner-password"
              type="password"
              value={ownerPassword}
              onChange={(e) => setOwnerPassword(e.target.value)}
              autoComplete="current-password"
              placeholder="Password OWNER saat ini"
            />
            <button type="submit" disabled={busy || ownerPassword.length === 0}>
              {saving ? "Menyimpan..." : "Buat Product"}
            </button>
          </form>
        </section>
      )}
    </AppShell>
  );
}
