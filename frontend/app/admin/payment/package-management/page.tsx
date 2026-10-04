"use client";

import {
  FormEvent,
  useEffect,
  useState,
} from "react";
import { useRouter } from "next/navigation";

import { AdminContentLoading } from "@/components/admin-content-loading";
import { AppShell } from "@/components/app-shell";
import {
  AuthUser,
  VipPackage,
  VipPackageManage,
  VipPackageUsage,
  changePaymentPackageLifecycle,
  createPaymentPackage,
  getMe,
  getPaymentPackageManage,
  getPaymentPackageUsage,
  getPaymentPackages,
  updatePaymentPackage,
} from "@/lib/api";


function rupiah(value: number | null) {
  if (value === null) {
    return "-";
  }

  return new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency: "IDR",
    maximumFractionDigits: 0,
  }).format(value);
}


export default function PackageManagementPage() {
  const router = useRouter();

  const [user, setUser] =
    useState<AuthUser | null>(null);

  const [packages, setPackages] =
    useState<VipPackage[]>([]);

  const [selected, setSelected] =
    useState<VipPackageManage | null>(null);

  const [usage, setUsage] =
    useState<VipPackageUsage | null>(null);

  const [usageLoading, setUsageLoading] =
    useState(false);

  const [nama, setNama] =
    useState("");

  const [harga, setHarga] =
    useState("");

  const [durationDays, setDurationDays] =
    useState("");

  const [groupId, setGroupId] =
    useState("");

  const [link, setLink] =
    useState("");

  const [bannerFileId, setBannerFileId] =
    useState("");

  const [caption, setCaption] =
    useState("");

  const [mode, setMode] =
    useState<"create" | "edit">("create");

  const [saving, setSaving] =
    useState(false);

  const [lifecycleBusy, setLifecycleBusy] =
    useState(false);

  // Covered high-risk package mutations require a fresh OWNER password.
  const [ownerPassword, setOwnerPassword] =
    useState("");

  function missingOwnerPassword(): boolean {
    if (ownerPassword.length > 0) {
      return false;
    }

    setError(
      "Password OWNER wajib diisi."
    );

    return true;
  }

  const [lifecycleReason, setLifecycleReason] =
    useState("");

  const [loading, setLoading] =
    useState(true);

  const [error, setError] =
    useState("");

  const [success, setSuccess] =
    useState("");


  async function loadPackages() {
    const response =
      await getPaymentPackages();

    setPackages(response.data);
  }


  function resetForm() {
    setSelected(null);
    setUsage(null);

    setMode("create");

    setNama("");
    setHarga("");
    setDurationDays("");
    setGroupId("");
    setLink("");
    setBannerFileId("");
    setCaption("");

    setLifecycleReason("");

    setError("");
    setSuccess("");
  }


  async function selectPackage(
    pkg: VipPackage
  ) {
    setError("");
    setSuccess("");
    setUsage(null);
    setUsageLoading(true);

    try {
      const [
        manageResponse,
        usageResponse,
      ] = await Promise.all([
        getPaymentPackageManage(
          pkg.id
        ),
        getPaymentPackageUsage(
          pkg.id
        ),
      ]);

      const data =
        manageResponse.data;

      setSelected(data);
      setUsage(
        usageResponse.data
      );

      setMode("edit");

      setNama(
        data.nama ?? ""
      );

      setHarga(
        data.harga !== null
          ? String(data.harga)
          : ""
      );

      setDurationDays(
        data.duration_days !== null
          ? String(data.duration_days)
          : ""
      );

      setGroupId(
        data.group_id !== null
          ? String(data.group_id)
          : ""
      );

      setLink(
        data.link ?? ""
      );

      setBannerFileId(
        data.banner_file_id ?? ""
      );

      setCaption(
        data.caption ?? ""
      );

      setLifecycleReason("");
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal membuka paket."
      );
    } finally {
      setUsageLoading(false);
    }
  }


  async function refreshSelectedUsage(
    packageId: number
  ) {
    setUsageLoading(true);

    try {
      const response =
        await getPaymentPackageUsage(
          packageId
        );

      setUsage(
        response.data
      );
    } finally {
      setUsageLoading(false);
    }
  }


  useEffect(() => {
    async function bootstrap() {
      try {
        const response =
          await getMe();

        if (
          response.data.role !==
          "OWNER"
        ) {
          router.replace(
            "/admin/payment"
          );

          return;
        }

        setUser(
          response.data
        );

        try {
          await loadPackages();
        } catch (e) {
          setError(
            e instanceof Error
              ? e.message
              : "Gagal memuat paket."
          );
        }
      } catch {
        router.replace(
          "/login"
        );

        return;
      } finally {
        setLoading(false);
      }
    }

    bootstrap();
  }, [router]);


  async function submit(
    e: FormEvent
  ) {
    e.preventDefault();

    setError("");
    setSuccess("");

    if (!nama.trim()) {
      setError(
        "Nama paket wajib diisi."
      );

      return;
    }

    const parsedHarga =
      Number(harga);

    if (
      !Number.isInteger(
        parsedHarga
      ) ||
      parsedHarga < 0
    ) {
      setError(
        "Harga harus berupa angka 0 atau lebih."
      );

      return;
    }

    const parsedGroupId =
      groupId.trim() === ""
        ? null
        : Number(groupId);

    const parsedDurationDays =
      durationDays.trim() === ""
        ? null
        : Number(durationDays);

    if (
      parsedDurationDays !== null &&
      (
        !Number.isInteger(
          parsedDurationDays
        ) ||
        parsedDurationDays < 1 ||
        parsedDurationDays > 3650
      )
    ) {
      setError(
        "Durasi harus 1-3650 hari atau kosong untuk lifetime."
      );

      return;
    }

    if (
      parsedGroupId !== null &&
      !Number.isInteger(
        parsedGroupId
      )
    ) {
      setError(
        "Group ID harus berupa angka."
      );

      return;
    }

    setSaving(true);

    try {
      if (
        mode === "edit" &&
        selected
      ) {
        if (missingOwnerPassword()) {
          setSaving(false);

          return;
        }

        const response =
          await updatePaymentPackage(
            selected.id,
            {
              nama:
                nama.trim(),

              harga:
                parsedHarga,

              duration_days:
                parsedDurationDays,

              group_id:
                parsedGroupId,

              link:
                link.trim() ||
                null,

              banner_file_id:
                bannerFileId.trim() ||
                null,

              caption:
                caption ||
                null,

              owner_password:
                ownerPassword,
            }
          );

        setSelected(
          response.data
        );

        await Promise.all([
          loadPackages(),
          refreshSelectedUsage(
            selected.id
          ),
        ]);

        setSuccess(
          "Paket berhasil diperbarui."
        );
      } else {
        await createPaymentPackage({
          nama:
            nama.trim(),

          harga:
            parsedHarga,

          duration_days:
            parsedDurationDays,

          group_id:
            parsedGroupId,

          link:
            link.trim() ||
            null,

          banner_file_id:
            bannerFileId.trim() ||
            null,

          caption:
            caption ||
            null,
        });

        await loadPackages();

        resetForm();

        setSuccess(
          "Paket baru berhasil dibuat."
        );
      }
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal menyimpan paket."
      );
    } finally {
      if (mode === "edit") {
        setOwnerPassword("");
      }

      setSaving(false);
    }
  }


  async function changeLifecycle(
    retired: boolean
  ) {
    if (!selected) {
      return;
    }

    if (lifecycleBusy) {
      return;
    }

    setError("");
    setSuccess("");

    if (
      lifecycleReason.trim().length < 3
    ) {
      setError(
        "Alasan lifecycle minimal 3 karakter."
      );

      return;
    }

    if (missingOwnerPassword()) {
      return;
    }

    setLifecycleBusy(true);

    try {
      const response =
        await changePaymentPackageLifecycle(
          selected.id,
          {
            retired,
            reason:
              lifecycleReason.trim(),
            owner_password: ownerPassword,
          }
        );

      await Promise.all([
        loadPackages(),
        refreshSelectedUsage(
          selected.id
        ),
      ]);

      setSelected((current) =>
        current
          ? {
              ...current,
              is_visible:
                response.data.is_visible,
            }
          : current
      );

      setSuccess(
        response.data.changed
          ? retired
            ? "Paket di-retire. Pembelian baru diblokir, histori tetap utuh."
            : "Paket diaktifkan kembali."
          : "Tidak ada perubahan lifecycle."
      );
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal mengubah lifecycle paket."
      );
    } finally {
      setOwnerPassword("");
      setLifecycleBusy(false);
    }
  }


  if (
    loading ||
    !user
  ) {
    return (
      <AppShell
        user={user}
        title="Package Management"
        subtitle="Kelola paket VIP Payment Bot · OWNER only"
      >
        <AdminContentLoading label="Package Management" rows={4} />
      </AppShell>
    );
  }


  const visiblePackages =
    packages.filter(
      (pkg) =>
        pkg.is_visible === 1
    ).length;


  return (
    <AppShell
      user={user}
      title="Package Management"
      subtitle="Kelola paket VIP Payment Bot · OWNER only"
    >
      {error && (
        <div
          className="errorBox"
          role="alert"
        >
          {error}
        </div>
      )}

      {success && (
        <div
          className="successBox"
          role="status"
        >
          {success}
        </div>
      )}


      <section className="pageHeaderRow">
        <div>
          <p className="eyebrow">
            PAYMENT / PAKET
          </p>

          <h1>
            Package Management
          </h1>

          <p className="muted">
            Visibility hanya berubah melalui lifecycle
            retire/reactivate, bukan lewat form.
          </p>
        </div>
      </section>


      <section className="opsLayout">
        <section className="card cardTable">
          <div className="tableToolbar">
            <div className="panelHeading">
              <div>
                <p className="eyebrow">
                  VIP PACKAGES
                </p>

                <h2>
                  Daftar Paket
                </h2>
              </div>
            </div>

            <div className="tableToolbarRight">
              <span className="panelMeta">
                {visiblePackages} visible ·{" "}
                {packages.length - visiblePackages} hidden
              </span>

              <button
                onClick={resetForm}
                type="button"
              >
                + Paket Baru
              </button>
            </div>
          </div>

          <div className="dataTableWrap">
            <table className="dataTable">
              <thead>
                <tr>
                  <th>
                    Paket
                  </th>

                  <th>
                    Harga
                  </th>

                  <th>
                    Durasi
                  </th>

                  <th>
                    Group ID
                  </th>

                  <th>
                    Status
                  </th>

                  <th>
                    Aksi
                  </th>
                </tr>
              </thead>

              <tbody>
                {packages.length === 0 && (
                  <tr>
                    <td colSpan={6}>
                      <div className="emptyState">
                        <strong>
                          Belum ada paket.
                        </strong>

                        <span>
                          Buat paket pertama agar
                          pembelian VIP tersedia di
                          Payment Bot.
                        </span>
                      </div>
                    </td>
                  </tr>
                )}

                {packages.map(
                  (pkg) => (
                    <tr
                      className={
                        selected?.id ===
                          pkg.id
                          ? "isSelected"
                          : pkg.is_visible === 1
                            ? undefined
                            : "isQuiet"
                      }
                      key={pkg.id}
                    >
                      <td>
                        <strong>
                          {pkg.nama ??
                            `Paket #${pkg.id}`}
                        </strong>

                        <small>
                          ID {pkg.id}
                        </small>
                      </td>

                      <td className="mono">
                        {rupiah(
                          pkg.harga
                        )}
                      </td>

                      <td>
                        {pkg.duration_days
                          ? `${pkg.duration_days} hari`
                          : "Lifetime"}
                      </td>

                      <td className="mono muted">
                        {pkg.group_id ??
                          "-"}
                      </td>

                      <td>
                        <span
                          className={`pill tableBadge ${
                            pkg.is_visible ===
                            1
                              ? "visible"
                              : "amber"
                          }`}
                        >
                          {pkg.is_visible ===
                          1
                            ? "visible"
                            : "hidden"}
                        </span>
                      </td>

                      <td>
                        <div className="botActions">
                          <button
                            className="secondaryButton smallButton"
                            onClick={() =>
                              void selectPackage(
                                pkg
                              )
                            }
                            type="button"
                          >
                            Edit
                          </button>
                        </div>
                      </td>
                    </tr>
                  )
                )}
              </tbody>
            </table>
          </div>

          {selected && (
            <div className="tableFooter">
              <span className="paginationInfo">
                Dipilih: Paket #
                {selected.id} ·{" "}
                {selected.nama ??
                  "-"}
              </span>

              <button
                className="secondaryButton smallButton"
                onClick={resetForm}
                type="button"
              >
                Tutup Edit
              </button>
            </div>
          )}
        </section>


        <section className="card cardDense">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">
                {mode === "edit"
                  ? "EDIT PACKAGE"
                  : "CREATE PACKAGE"}
              </p>

              <h2>
                {mode === "edit"
                  ? `Edit Paket #${selected?.id}`
                  : "Tambah Paket"}
              </h2>
            </div>
          </div>

          <form
            className="adminForm adminFormDense"
            onSubmit={submit}
          >
            <label>
              Nama Paket
            </label>

            <input
              value={nama}
              onChange={(e) =>
                setNama(
                  e.target.value
                )
              }
              placeholder="Contoh: VIP Premium"
              required
            />

            <label>
              Harga
            </label>

            <input
              type="number"
              min="0"
              value={harga}
              onChange={(e) =>
                setHarga(
                  e.target.value
                )
              }
              placeholder="50000"
              required
            />

            <label>
              Durasi Akses (hari)
            </label>

            <input
              type="number"
              min="1"
              max="3650"
              value={durationDays}
              onChange={(e) =>
                setDurationDays(
                  e.target.value
                )
              }
              placeholder="Kosong = lifetime"
            />

            <p className="fieldHint">
              Perubahan durasi hanya berlaku untuk entitlement baru atau perpanjangan berikutnya.
            </p>

            <label>
              Telegram Group ID
            </label>

            <input
              type="number"
              value={groupId}
              onChange={(e) =>
                setGroupId(
                  e.target.value
                )
              }
              placeholder="-1001234567890"
            />

            <label>
              Invite Link
            </label>

            <input
              value={link}
              onChange={(e) =>
                setLink(
                  e.target.value
                )
              }
              placeholder="https://t.me/+..."
            />

            <label>
              Banner File ID
            </label>

            <input
              value={bannerFileId}
              onChange={(e) =>
                setBannerFileId(
                  e.target.value
                )
              }
              placeholder="Telegram file_id"
            />

            <label>
              Caption
            </label>

            <textarea
              value={caption}
              onChange={(e) =>
                setCaption(
                  e.target.value
                )
              }
              placeholder="Caption paket..."
              rows={6}
            />

            <p className="fieldHint">
              Visibility hanya dikontrol via lifecycle
              retire/reactivate di bawah. Retired =
              hidden, aktif = visible.
            </p>

            <button
              disabled={
                saving ||
                (
                  mode === "edit" &&
                  ownerPassword.length === 0
                )
              }
              type="submit"
            >
              {saving
                ? "Menyimpan..."
                : mode === "edit"
                  ? "Simpan Perubahan"
                  : "Buat Paket"}
            </button>
          </form>

          {mode === "edit" && (
            <button
              className="secondaryButton"
              onClick={resetForm}
              style={{
                width: "100%",
              }}
              type="button"
            >
              Batal Edit
            </button>
          )}
        </section>
      </section>


      {mode === "edit" && (
        <section className="card cardDense">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">
                PACKAGE SAFETY
              </p>

              <h2>
                Dependency Check
              </h2>
            </div>

            <span className="panelMeta">
              Paket #
              {selected?.id}
            </span>
          </div>

          {usageLoading && (
            <p className="loadingInline">
              <span
                className="spinner"
                aria-hidden="true"
              />

              Memeriksa pemakaian
              paket...
            </p>
          )}

          {!usageLoading &&
            usage && (
              <>
                <div className="inlineStats">
                  <div className="inlineStat isSuccess">
                    <span>
                      Active
                      Entitlements
                    </span>

                    <strong>
                      {
                        usage.entitlements_active
                      }
                    </strong>
                  </div>

                  <div className="inlineStat">
                    <span>
                      Total
                      Entitlements
                    </span>

                    <strong>
                      {
                        usage.entitlements_total
                      }
                    </strong>
                  </div>

                  <div className="inlineStat isSuccess">
                    <span>
                      Active Member
                      Links
                    </span>

                    <strong>
                      {
                        usage.member_links_active
                      }
                    </strong>
                  </div>

                  <div className="inlineStat">
                    <span>
                      Total Member
                      Links
                    </span>

                    <strong>
                      {
                        usage.member_links_total
                      }
                    </strong>
                  </div>

                  <div className="inlineStat">
                    <span>
                      Transaction
                      Items
                    </span>

                    <strong>
                      {
                        usage.transaction_items_total
                      }
                    </strong>
                  </div>
                </div>
                <div
                  className={`noteBox ${
                    usage.has_dependencies
                      ? "warning"
                      : "success"
                  }`}
                >
                  <strong>
                    {usage.has_dependencies
                      ? "Paket ini sudah digunakan."
                      : "Belum ada dependency langsung."}
                  </strong>

                  <p>
                    {usage.has_dependencies
                      ? "Perubahan nama, harga, group, atau invite link perlu dilakukan dengan hati-hati. Hide masih diperbolehkan karena tidak menghapus histori maupun entitlement."
                      : "Paket belum memiliki entitlement, member link, atau transaction item yang terhubung langsung."}
                  </p>
                </div>

                <div className="noteBox">
                  <strong>
                    Lifecycle aman
                  </strong>

                  <p>
                    Retire mencegah pembelian/penggunaan baru setelah
                    retire commit, tanpa menghapus histori, entitlement,
                    atau audit. Hard delete dinonaktifkan di V1;
                    gunakan retire/inactive.
                  </p>

                  <div className="adminForm adminFormDense">
                    <label htmlFor="package-owner-password">
                      Password OWNER saat ini
                    </label>

                    <input
                      autoComplete="current-password"
                      id="package-owner-password"
                      onChange={(e) =>
                        setOwnerPassword(
                          e.target.value
                        )
                      }
                      type="password"
                      value={ownerPassword}
                    />

                    <p className="fieldHint">
                      Wajib untuk memperbarui paket dan
                      mengubah lifecycle. Field
                      dikosongkan setelah setiap
                      percobaan.
                    </p>

                    <label>
                      Alasan lifecycle / hapus
                    </label>

                    <textarea
                      value={lifecycleReason}
                      onChange={(e) =>
                        setLifecycleReason(
                          e.target.value
                        )
                      }
                      rows={3}
                      placeholder="Minimal 3 karakter, tanpa secret."
                    />
                  </div>

                  <div
                    className="botActions"
                    style={{
                      marginTop:
                        "4px",
                    }}
                  >
                    <button
                      type="button"
                      className="smallButton dangerButton"
                      disabled={
                        lifecycleBusy ||
                        !selected ||
                        ownerPassword.length === 0
                      }
                      onClick={() =>
                        void changeLifecycle(true)
                      }
                    >
                      {lifecycleBusy
                        ? "Memproses..."
                        : "Retire Paket"}
                    </button>

                    <button
                      type="button"
                      className="secondaryButton smallButton"
                      disabled={
                        lifecycleBusy ||
                        !selected ||
                        ownerPassword.length === 0
                      }
                      onClick={() =>
                        void changeLifecycle(false)
                      }
                    >
                      {lifecycleBusy
                        ? "Memproses..."
                        : "Aktifkan Kembali"}
                    </button>
                  </div>

                  <div className="dangerZone">
                    <p className="fieldHint">
                      Hard delete disabled; retire package instead.
                    </p>

                    <button
                      type="button"
                      className="secondaryButton smallButton"
                      disabled
                      title="Hard delete disabled; retire package instead."
                      style={{
                        width: "100%",
                      }}
                    >
                      Hapus Permanen (Disabled)
                    </button>
                  </div>
                </div>

                <div className="noteBox">
                  <strong>
                    Catatan transaksi legacy
                  </strong>

                  <p>
                    {
                      usage.legacy_transaction_note
                    }
                  </p>
                </div>
                <div className="noteBox info">
                  <strong>
                    Lifecycle adalah satu-satunya kontrol visibility
                  </strong>

                  <p>
                    Retire/reactivate resmi dengan alasan dan audit
                    adalah satu-satunya cara mengubah visibility;
                    histori Payment tetap aman.
                  </p>
                </div>
              </>
            )}
        </section>
      )}
    </AppShell>
  );
}