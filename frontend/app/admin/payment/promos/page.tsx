"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { AdminContentLoading } from "@/components/admin-content-loading";
import { AppShell } from "@/components/app-shell";
import { Select } from "@/components/select";
import { AuthUser, getMe } from "@/lib/api";
import {
  PaymentPromo,
  PaymentPromoType,
  createPaymentPromo,
  getPaymentPromo,
  getPaymentPromos,
  updatePaymentPromo,
  updatePaymentPromoLifecycle,
} from "@/lib/payment-promos";

function rupiah(value: number | null) {
  if (value === null) return "-";
  return new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency: "IDR",
    maximumFractionDigits: 0,
  }).format(value);
}

function promoValue(promo: PaymentPromo) {
  return promo.type === "fixed" ? rupiah(promo.harga) : `${promo.persen ?? 0}%`;
}

function quotaExhausted(promo: PaymentPromo) {
  return promo.kuota !== null && promo.terpakai >= promo.kuota;
}

function formatType(type: PaymentPromoType) {
  return type === "fixed" ? "Potongan tetap" : "Persentase";
}

const PROMO_CODE_PATTERN = /^[A-Z0-9_-]+$/;
const INVALID_PROMO_CODE_MESSAGE =
  "Kode promo hanya boleh berisi huruf A-Z, angka, tanda - dan _.";

export default function PaymentPromosPage() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [promos, setPromos] = useState<PaymentPromo[]>([]);
  const [selected, setSelected] = useState<PaymentPromo | null>(null);
  const [mode, setMode] = useState<"create" | "edit">("create");
  const [kode, setKode] = useState("");
  const [type, setType] = useState<PaymentPromoType>("fixed");
  const [harga, setHarga] = useState("");
  const [persen, setPersen] = useState("");
  const [kuota, setKuota] = useState("");
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [pendingLifecycle, setPendingLifecycle] = useState("");
  // Covered high-risk promo mutations require a fresh OWNER password.
  const [ownerPassword, setOwnerPassword] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const interactionPending =
    detailLoading || saving || pendingLifecycle !== "";

  function missingOwnerPassword(): boolean {
    if (ownerPassword.length > 0) {
      return false;
    }
    setError("Password OWNER wajib diisi.");
    return true;
  }

  function applyPromo(promo: PaymentPromo) {
    setSelected(promo);
    setMode("edit");
    setKode(promo.kode);
    setType(promo.type);
    setHarga(promo.harga === null ? "" : String(promo.harga));
    setPersen(promo.persen === null ? "" : String(promo.persen));
    setKuota(promo.kuota === null ? "" : String(promo.kuota));
  }

  function resetForm() {
    setSelected(null);
    setMode("create");
    setKode("");
    setType("fixed");
    setHarga("");
    setPersen("");
    setKuota("");
    setError("");
    setSuccess("");
  }

  async function loadPromos() {
    const response = await getPaymentPromos();
    setPromos(response.data);
  }

  useEffect(() => {
    let cancelled = false;

    async function bootstrap() {
      try {
        const me = await getMe();
        if (cancelled) return;
        if (me.data.role !== "OWNER") {
          router.replace("/admin/payment");
          return;
        }
        setUser(me.data);
        try {
          await loadPromos();
        } catch (e) {
          setError(e instanceof Error ? e.message : "Gagal memuat promo.");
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

  async function selectPromo(promo: PaymentPromo) {
    if (interactionPending) return;
    setError("");
    setSuccess("");
    setDetailLoading(true);
    try {
      const response = await getPaymentPromo(promo.kode);
      applyPromo(response.data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Gagal memuat detail promo.");
    } finally {
      setDetailLoading(false);
    }
  }

  function parseNonNegativeInteger(value: string, label: string): number | null {
    if (value.trim() === "") return null;
    const parsed = Number(value);
    if (!Number.isInteger(parsed) || parsed < 0) {
      throw new Error(`${label} harus berupa bilangan bulat 0 atau lebih.`);
    }
    return parsed;
  }

  function parseKuota(value: string): number {
    if (value.trim() === "") {
      throw new Error("Kuota wajib diisi minimal 1.");
    }
    const parsed = Number(value);
    if (!Number.isInteger(parsed) || parsed < 1) {
      throw new Error("Kuota harus berupa bilangan bulat minimal 1.");
    }
    return parsed;
  }

  function getDiscountValues() {
    if (type === "fixed") {
      const parsedHarga = parseNonNegativeInteger(harga, "Harga");
      if (parsedHarga === null) {
        throw new Error("Harga wajib diisi untuk promo fixed.");
      }
      return { harga: parsedHarga, persen: null };
    }

    const parsedPersen = parseNonNegativeInteger(persen, "Persen");
    if (parsedPersen === null) {
      throw new Error("Persen wajib diisi untuk promo percent.");
    }
    if (parsedPersen > 100) {
      throw new Error("Persen harus berada di antara 0 dan 100.");
    }
    return { harga: null, persen: parsedPersen };
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (interactionPending) return;
    setError("");
    setSuccess("");

    try {
      const parsedKode = kode.trim().toUpperCase();
      if (!parsedKode) throw new Error("Kode promo wajib diisi.");
      if (!PROMO_CODE_PATTERN.test(parsedKode)) {
        throw new Error(INVALID_PROMO_CODE_MESSAGE);
      }
      const values = getDiscountValues();
      const parsedKuota = parseKuota(kuota);

      setSaving(true);
      if (mode === "create") {
        const response = await createPaymentPromo({
          kode: parsedKode,
          kuota: parsedKuota,
          type,
          ...values,
        });
        setPromos((current) =>
          [...current, response.data].sort((a, b) => a.kode.localeCompare(b.kode)),
        );
        resetForm();
        setSuccess(`Promo ${response.data.kode} berhasil dibuat.`);
      } else if (selected) {
        if (missingOwnerPassword()) return;
        const response = await updatePaymentPromo(selected.kode, {
          kuota: parsedKuota,
          type,
          ...values,
          owner_password: ownerPassword,
        });
        setPromos((current) =>
          current.map((promo) =>
            promo.kode === response.data.kode ? response.data : promo,
          ),
        );
        applyPromo(response.data);
        setSuccess(`Promo ${response.data.kode} berhasil diperbarui.`);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Gagal menyimpan promo.");
    } finally {
      if (mode === "edit") setOwnerPassword("");
      setSaving(false);
    }
  }

  async function toggleLifecycle(promo: PaymentPromo) {
    if (interactionPending) return;
    const nextState = !promo.is_active;
    const action = nextState ? "mengaktifkan" : "menonaktifkan";
    if (!window.confirm(`Yakin ingin ${action} promo ${promo.kode}?`)) return;

    setError("");
    setSuccess("");
    if (missingOwnerPassword()) return;
    setPendingLifecycle(promo.kode);
    try {
      const response = await updatePaymentPromoLifecycle(promo.kode, {
        is_active: nextState,
        owner_password: ownerPassword,
      });
      setPromos((current) =>
        current.map((item) =>
          item.kode === response.data.kode ? response.data : item,
        ),
      );
      if (selected?.kode === response.data.kode) setSelected(response.data);
      setSuccess(
        `Promo ${response.data.kode} berhasil ${nextState ? "diaktifkan" : "dinonaktifkan"}.`,
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Gagal mengubah status promo.");
    } finally {
      setOwnerPassword("");
      setPendingLifecycle("");
    }
  }

  if (loading || !user) {
    return (
      <AppShell user={user} title="Promo Management" subtitle="Kelola promo pembayaran dan lifecycle-nya.">
        <AdminContentLoading label="Promo Management" rows={4} />
      </AppShell>
    );
  }

  return (
    <AppShell user={user} title="Promo Management" subtitle="Kelola promo pembayaran dan lifecycle-nya.">
      {error && <div className="errorBox" role="alert">{error}</div>}
      {success && <div className="successBox" role="status">{success}</div>}

      <section className="pageHeaderRow">
        <div>
          <p className="eyebrow">PAYMENT / PROMO</p>
          <h1>Promo Management</h1>
          <p className="muted">Promo inactive tidak menerima reservation baru. Kuota tetap merepresentasikan kuota.</p>
        </div>
      </section>

      <section className="inlineStats">
        <div className="inlineStat">
          <span>Total promo</span>
          <strong>{promos.length}</strong>
        </div>
        <div className="inlineStat isSuccess">
          <span>Aktif</span>
          <strong>{promos.filter((promo) => promo.is_active).length}</strong>
        </div>
        <div className="inlineStat">
          <span>Nonaktif</span>
          <strong>{promos.filter((promo) => !promo.is_active).length}</strong>
        </div>
      </section>

      <section className="opsLayout">
        <section className="card cardTable">
          <div className="tableToolbar">
            <div className="panelHeading">
              <div>
                <p className="eyebrow">PROMO CODES</p>
                <h2>Daftar Promo</h2>
              </div>
            </div>

            <div className="tableToolbarRight">
              <span className="panelMeta">{promos.length} item</span>
              <button disabled={interactionPending} onClick={resetForm} type="button">+ Promo Baru</button>
            </div>
          </div>

          <div className="dataTableWrap">
            <table className="dataTable">
              <thead>
                <tr>
                  <th>Kode</th>
                  <th>Tipe</th>
                  <th>Nilai</th>
                  <th>Kuota</th>
                  <th>Terpakai</th>
                  <th>Status</th>
                  <th>Aksi</th>
                </tr>
              </thead>

              <tbody>
                {promos.length === 0 && (
                  <tr>
                    <td colSpan={7}>
                      <div className="emptyState">
                        <strong>Belum ada promo</strong>
                        <span>Buat promo pertama untuk mulai memberi potongan pembayaran.</span>
                      </div>
                    </td>
                  </tr>
                )}

                {promos.map((promo) => (
                  <tr
                    className={
                      selected?.kode === promo.kode
                        ? "isSelected"
                        : promo.is_active
                          ? undefined
                          : "isQuiet"
                    }
                    key={promo.kode}
                  >
                    <td>
                      <button
                        className="secondaryButton smallButton mono"
                        disabled={interactionPending}
                        onClick={() => selectPromo(promo)}
                        title={`Edit promo ${promo.kode}`}
                        type="button"
                      >
                        {promo.kode}
                      </button>
                    </td>

                    <td className="muted">{formatType(promo.type)}</td>

                    <td className="mono">{promoValue(promo)}</td>

                    <td
                      className="mono"
                      title={
                        promo.kuota === null
                          ? "Kuota tidak terbatas"
                          : undefined
                      }
                    >
                      {promo.kuota === null ? "∞" : promo.kuota}
                    </td>

                    <td
                      className={`mono ${
                        quotaExhausted(promo) ? "cellAlert" : undefined
                      }`}
                    >
                      {promo.terpakai}
                    </td>

                    <td>
                      <span className={`pill tableBadge ${promo.is_active ? "active" : "amber"}`}>
                        {promo.is_active ? "Aktif" : "Nonaktif"}
                      </span>
                    </td>

                    <td>
                      <div className="botActions">
                        <button className="secondaryButton smallButton" disabled={interactionPending} onClick={() => selectPromo(promo)} type="button">
                          Edit
                        </button>
                        <button
                          className={`smallButton ${
                            promo.is_active ? "dangerButton" : "secondaryButton"
                          }`}
                          disabled={interactionPending || ownerPassword.length === 0}
                          onClick={() => toggleLifecycle(promo)}
                          type="button"
                        >
                          {pendingLifecycle === promo.kode ? "Memproses..." : promo.is_active ? "Nonaktifkan" : "Aktifkan"}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="card cardDense">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">{mode === "edit" ? "EDIT PROMO" : "CREATE PROMO"}</p>
              <h2>{mode === "edit" ? `Edit ${selected?.kode}` : "Buat Promo Baru"}</h2>
            </div>
          </div>

          <form className="adminForm adminFormDense" onSubmit={submit}>
            <label htmlFor="promo-code">Kode promo</label>
            <input id="promo-code" maxLength={100} disabled={mode === "edit" || interactionPending} onChange={(event) => setKode(event.target.value)} placeholder="Contoh: HEMAT10" value={kode} />
            {mode === "edit" && <p className="fieldHint">Kode promo tidak dapat diubah setelah dibuat.</p>}

            <label htmlFor="promo-type">Tipe promo</label>
            <Select
              id="promo-type"
              disabled={interactionPending}
              value={type}
              onChange={(v) => setType(v as PaymentPromoType)}
              options={[
                { value: "fixed", label: "Fixed — potongan nominal" },
                { value: "percent", label: "Percent — potongan persentase" },
              ]}
            />

            {type === "fixed" ? (
              <>
                <label htmlFor="promo-harga">Harga potongan</label>
                <input id="promo-harga" min="0" step="1" type="number" disabled={interactionPending} onChange={(event) => setHarga(event.target.value)} placeholder="5000" value={harga} />
                <p className="fieldHint">Masukkan nominal Rupiah tanpa desimal.</p>
              </>
            ) : (
              <>
                <label htmlFor="promo-persen">Persentase potongan</label>
                <div className="inputSuffix"><input id="promo-persen" min="0" max="100" step="1" type="number" disabled={interactionPending} onChange={(event) => setPersen(event.target.value)} placeholder="10" value={persen} /><span>%</span></div>
                <p className="fieldHint">Nilai harus berada di antara 0 dan 100.</p>
              </>
            )}

            <label htmlFor="promo-kuota">Kuota</label>
            <input id="promo-kuota" min="1" step="1" type="number" disabled={interactionPending} onChange={(event) => setKuota(event.target.value)} placeholder="10" value={kuota} />
            <p className="fieldHint">Wajib diisi minimal 1. Promo tanpa kuota tidak dapat dipakai saat redemption.</p>

            {mode === "edit" && (
              <p className="fieldHint">Simpan perubahan memerlukan password OWNER saat ini.</p>
            )}

            <label htmlFor="promo-owner-password">Password OWNER saat ini</label>
            <input
              autoComplete="current-password"
              id="promo-owner-password"
              onChange={(event) => setOwnerPassword(event.target.value)}
              type="password"
              value={ownerPassword}
            />
            <p className="fieldHint">Wajib untuk memperbarui promo dan mengubah status promo. Field dikosongkan setelah setiap percobaan.</p>

            <button disabled={interactionPending || (mode === "edit" && ownerPassword.length === 0)} type="submit">{saving ? "Menyimpan..." : mode === "edit" ? "Simpan Perubahan" : "Buat Promo"}</button>
          </form>

          {mode === "edit" && <button className="secondaryButton" disabled={interactionPending} onClick={resetForm} type="button">Batal Edit</button>}
        </section>
      </section>
    </AppShell>
  );
}
