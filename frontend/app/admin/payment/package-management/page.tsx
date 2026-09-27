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

    setLifecycleBusy(true);

    try {
      const response =
        await changePaymentPackageLifecycle(
          selected.id,
          {
            retired,
            reason:
              lifecycleReason.trim(),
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


  return (
    <AppShell
      user={user}
      title="Package Management"
      subtitle="Kelola paket VIP Payment Bot · OWNER only"
    >
      {error && (
        <div className="errorBox">
          {error}
        </div>
      )}

      {success && (
        <div
          style={{
            marginBottom: "18px",
            padding: "12px 14px",
            border:
              "1px solid #bbf7d0",
            borderRadius: "10px",
            background: "#f0fdf4",
            color: "#166534",
            fontSize: "13px",
          }}
        >
          {success}
        </div>
      )}

      <section className="grid">
        <section className="card">
          <p className="eyebrow">
            VIP PACKAGES
          </p>

          <h2>
            Daftar Paket
          </h2>

          <button
            className="secondaryButton"
            onClick={resetForm}
            style={{
              marginBottom: "12px",
            }}
          >
            + Tambah Paket Baru
          </button>

          <div className="moduleList">
            {packages.length === 0 && (
              <div className="moduleRow">
                <span className="muted">
                  Belum ada paket.
                </span>
              </div>
            )}

            {packages.map(
              (pkg) => (
                <div
                  className="moduleRow"
                  key={pkg.id}
                  style={
                    selected?.id ===
                    pkg.id
                      ? {
                          background:
                            "#f8fafc",
                        }
                      : undefined
                  }
                >
                  <div>
                    <strong>
                      {pkg.nama ??
                        `Paket #${pkg.id}`}
                    </strong>

                    <span>
                      ID {pkg.id} ·{" "}
                      {rupiah(
                        pkg.harga
                      )}
                    </span>

                    <span>
                      Durasi:{" "}
                      {pkg.duration_days
                        ? `${pkg.duration_days} hari`
                        : "Lifetime"}
                    </span>

                    <span>
                      Group ID:{" "}
                      {pkg.group_id ??
                        "-"}
                    </span>
                  </div>

                  <div className="botActions">
                    <span
                      className={`pill ${
                        pkg.is_visible ===
                        1
                          ? "online"
                          : "offline"
                      }`}
                    >
                      {pkg.is_visible ===
                      1
                        ? "visible"
                        : "hidden"}
                    </span>

                    <button
                      className="secondaryButton smallButton"
                      onClick={() =>
                        selectPackage(
                          pkg
                        )
                      }
                    >
                      Edit
                    </button>
                  </div>
                </div>
              )
            )}
          </div>
        </section>


        <section className="card">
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

          <form
            className="adminForm"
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

            <p className="muted">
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
              rows={8}
              style={{
                width: "100%",
                padding:
                  "12px 13px",
                border:
                  "1px solid #e2e8f0",
                borderRadius:
                  "10px",
                resize:
                  "vertical",
                font:
                  "inherit",
              }}
            />

            <p className="muted">
              Visibility hanya dikontrol via lifecycle
              retire/reactivate di bawah. Retired =
              hidden, aktif = visible.
            </p>

            <button
              disabled={saving}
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
                marginTop: "10px",
              }}
            >
              Batal Edit
            </button>
          )}
        </section>
      </section>


      {mode === "edit" && (
        <section
          className="card dashboardSection"
          style={{
            marginTop: "20px",
          }}
        >
          <p className="eyebrow">
            PACKAGE SAFETY
          </p>

          <h2>
            Dependency Check
          </h2>

          {usageLoading && (
            <p className="muted">
              Memeriksa pemakaian paket...
            </p>
          )}

          {!usageLoading &&
            usage && (
              <>
                <div className="statsGrid">
                  <div className="statCard">
                    <span>
                      Active Entitlements
                    </span>

                    <strong>
                      {
                        usage.entitlements_active
                      }
                    </strong>
                  </div>

                  <div className="statCard">
                    <span>
                      Total Entitlements
                    </span>

                    <strong>
                      {
                        usage.entitlements_total
                      }
                    </strong>
                  </div>

                  <div className="statCard">
                    <span>
                      Active Member Links
                    </span>

                    <strong>
                      {
                        usage.member_links_active
                      }
                    </strong>
                  </div>

                  <div className="statCard">
                    <span>
                      Total Member Links
                    </span>

                    <strong>
                      {
                        usage.member_links_total
                      }
                    </strong>
                  </div>

                  <div className="statCard">
                    <span>
                      Transaction Items
                    </span>

                    <strong>
                      {
                        usage.transaction_items_total
                      }
                    </strong>
                  </div>
                </div>

                <div
                  style={{
                    marginTop:
                      "18px",
                    padding:
                      "14px 16px",
                    borderRadius:
                      "10px",
                    border:
                      usage.has_dependencies
                        ? "1px solid #fde68a"
                        : "1px solid #bbf7d0",
                    background:
                      usage.has_dependencies
                        ? "#fffbeb"
                        : "#f0fdf4",
                  }}
                >
                  <strong>
                    {usage.has_dependencies
                      ? "Paket ini sudah digunakan."
                      : "Belum ada dependency langsung."}
                  </strong>

                  <p
                    style={{
                      margin:
                        "8px 0 0",
                      fontSize:
                        "13px",
                      lineHeight:
                        "1.6",
                    }}
                  >
                    {usage.has_dependencies
                      ? "Perubahan nama, harga, group, atau invite link perlu dilakukan dengan hati-hati. Hide masih diperbolehkan karena tidak menghapus histori maupun entitlement."
                      : "Paket belum memiliki entitlement, member link, atau transaction item yang terhubung langsung."}
                  </p>
                </div>

                <div
                  style={{
                    marginTop:
                      "12px",
                    padding:
                      "14px 16px",
                    border:
                      "1px solid #e2e8f0",
                    borderRadius:
                      "10px",
                    background:
                      "#f8fafc",
                  }}
                >
                  <strong>
                    Lifecycle aman
                  </strong>

                  <p
                    style={{
                      margin:
                        "8px 0 12px",
                      fontSize:
                        "13px",
                      lineHeight:
                        "1.6",
                    }}
                  >
                    Retire mencegah pembelian/penggunaan baru setelah
                    retire commit, tanpa menghapus histori, entitlement,
                    atau audit. Hard delete dinonaktifkan di V1;
                    gunakan retire/inactive.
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
                    style={{
                      width: "100%",
                      padding:
                        "12px 13px",
                      border:
                        "1px solid #e2e8f0",
                      borderRadius:
                        "10px",
                      resize:
                        "vertical",
                      font:
                        "inherit",
                    }}
                  />

                  <div
                    style={{
                      display: "flex",
                      gap: "10px",
                      flexWrap: "wrap",
                      marginTop: "12px",
                    }}
                  >
                    <button
                      type="button"
                      className="secondaryButton"
                      disabled={
                        lifecycleBusy ||
                        !selected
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
                      className="secondaryButton"
                      disabled={
                        lifecycleBusy ||
                        !selected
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

                  <div
                    style={{
                      marginTop: "16px",
                      paddingTop: "12px",
                      borderTop:
                        "1px solid #fecaca",
                    }}
                  >
                    <p className="muted">
                      Hard delete disabled; retire package instead.
                    </p>

                    <button
                      type="button"
                      className="secondaryButton"
                      disabled
                      title="Hard delete disabled; retire package instead."
                      style={{
                        width: "100%",
                        marginTop: "10px",
                      }}
                    >
                      Hapus Permanen (Disabled)
                    </button>
                  </div>
                </div>

                <div
                  style={{
                    marginTop:
                      "12px",
                    padding:
                      "14px 16px",
                    border:
                      "1px solid #e2e8f0",
                    borderRadius:
                      "10px",
                    background:
                      "#f8fafc",
                  }}
                >
                  <strong>
                    Catatan transaksi legacy
                  </strong>

                  <p
                    className="muted"
                    style={{
                      margin:
                        "8px 0 0",
                      lineHeight:
                        "1.6",
                    }}
                  >
                    {
                      usage.legacy_transaction_note
                    }
                  </p>
                </div>

                <div
                  style={{
                    marginTop:
                      "12px",
                    padding:
                      "14px 16px",
                    border:
                      "1px solid #bbf7d0",
                    borderRadius:
                      "10px",
                    background:
                      "#f0fdf4",
                  }}
                >
                    <strong>
                      Lifecycle adalah satu-satunya kontrol visibility
                    </strong>

                    <p
                      style={{
                        margin:
                          "8px 0 0",
                        fontSize:
                          "13px",
                        lineHeight:
                          "1.6",
                      }}
                    >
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