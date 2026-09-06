"use client";

import {
  FormEvent,
  useEffect,
  useState,
} from "react";
import { useRouter } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import {
  AuthUser,
  VipPackage,
  VipPackageManage,
  createPaymentPackage,
  getMe,
  getPaymentPackageManage,
  getPaymentPackages,
  updatePaymentPackage,
} from "@/lib/api";

function rupiah(value: number | null) {
  if (value === null) return "-";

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

  const [nama, setNama] = useState("");
  const [harga, setHarga] = useState("");
  const [groupId, setGroupId] = useState("");
  const [link, setLink] = useState("");
  const [bannerFileId, setBannerFileId] =
    useState("");
  const [caption, setCaption] = useState("");
  const [isVisible, setIsVisible] =
    useState(true);

  const [mode, setMode] =
    useState<"create" | "edit">("create");

  const [saving, setSaving] =
    useState(false);

  const [error, setError] = useState("");
  const [success, setSuccess] =
    useState("");

  async function loadPackages() {
    const response =
      await getPaymentPackages();

    setPackages(response.data);
  }

  function resetForm() {
    setSelected(null);
    setMode("create");

    setNama("");
    setHarga("");
    setGroupId("");
    setLink("");
    setBannerFileId("");
    setCaption("");
    setIsVisible(true);

    setError("");
    setSuccess("");
  }

  async function selectPackage(
    pkg: VipPackage
  ) {
    setError("");
    setSuccess("");

    try {
      const response =
        await getPaymentPackageManage(
          pkg.id
        );

      const data = response.data;

      setSelected(data);
      setMode("edit");

      setNama(data.nama ?? "");
      setHarga(
        data.harga !== null
          ? String(data.harga)
          : ""
      );
      setGroupId(
        data.group_id !== null
          ? String(data.group_id)
          : ""
      );
      setLink(data.link ?? "");
      setBannerFileId(
        data.banner_file_id ?? ""
      );
      setCaption(data.caption ?? "");
      setIsVisible(
        data.is_visible === 1
      );
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal membuka paket."
      );
    }
  }

  useEffect(() => {
    getMe()
      .then(async (response) => {
        if (
          response.data.role !== "OWNER"
        ) {
          router.replace("/payment");
          return;
        }

        setUser(response.data);
        await loadPackages();
      })
      .catch(() => {
        router.replace("/login");
      });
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

    const parsedHarga = Number(harga);

    if (
      !Number.isInteger(parsedHarga) ||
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

    if (
      parsedGroupId !== null &&
      !Number.isInteger(parsedGroupId)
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
        await updatePaymentPackage(
          selected.id,
          {
            nama: nama.trim(),
            harga: parsedHarga,
            group_id: parsedGroupId,
            link:
              link.trim() || null,
            banner_file_id:
              bannerFileId.trim() ||
              null,
            caption:
              caption || null,
            is_visible:
              isVisible ? 1 : 0,
          }
        );

        setSuccess(
          "Paket berhasil diperbarui."
        );
      } else {
        await createPaymentPackage({
          nama: nama.trim(),
          harga: parsedHarga,
          group_id: parsedGroupId,
          link:
            link.trim() || null,
          banner_file_id:
            bannerFileId.trim() ||
            null,
          caption:
            caption || null,
          is_visible:
            isVisible ? 1 : 0,
        });

        setSuccess(
          "Paket baru berhasil dibuat."
        );

        resetForm();

        setSuccess(
          "Paket baru berhasil dibuat."
        );
      }

      await loadPackages();

      if (
        mode === "edit" &&
        selected
      ) {
        const refreshed =
          await getPaymentPackageManage(
            selected.id
          );

        setSelected(
          refreshed.data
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

  async function toggleVisibility(
    pkg: VipPackage
  ) {
    setError("");
    setSuccess("");

    try {
      await updatePaymentPackage(
        pkg.id,
        {
          is_visible:
            pkg.is_visible === 1
              ? 0
              : 1,
        }
      );

      await loadPackages();

      setSuccess(
        pkg.is_visible === 1
          ? "Paket disembunyikan."
          : "Paket ditampilkan."
      );

      if (
        selected?.id === pkg.id
      ) {
        const refreshed =
          await getPaymentPackageManage(
            pkg.id
          );

        setSelected(
          refreshed.data
        );

        setIsVisible(
          refreshed.data.is_visible === 1
        );
      }
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal mengubah visibility."
      );
    }
  }

  if (!user) {
    return (
      <main className="loadingPage">
        Memuat Package Management...
      </main>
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
            {packages.map((pkg) => (
              <div
                className="moduleRow"
                key={pkg.id}
              >
                <div>
                  <strong>
                    {pkg.nama ??
                      `Paket #${pkg.id}`}
                  </strong>

                  <span>
                    ID {pkg.id} ·{" "}
                    {rupiah(pkg.harga)}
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
                      pkg.is_visible === 1
                        ? "online"
                        : "offline"
                    }`}
                  >
                    {pkg.is_visible === 1
                      ? "visible"
                      : "hidden"}
                  </span>

                  <button
                    className="secondaryButton smallButton"
                    onClick={() =>
                      selectPackage(pkg)
                    }
                  >
                    Edit
                  </button>

                  <button
                    className="secondaryButton smallButton"
                    onClick={() =>
                      toggleVisibility(
                        pkg
                      )
                    }
                  >
                    {pkg.is_visible === 1
                      ? "Hide"
                      : "Show"}
                  </button>
                </div>
              </div>
            ))}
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
            <label>Nama Paket</label>

            <input
              value={nama}
              onChange={(e) =>
                setNama(e.target.value)
              }
              placeholder="Contoh: VIP Premium"
              required
            />

            <label>Harga</label>

            <input
              type="number"
              min="0"
              value={harga}
              onChange={(e) =>
                setHarga(e.target.value)
              }
              placeholder="50000"
              required
            />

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
                setLink(e.target.value)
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

            <label>Caption</label>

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
                padding: "12px 13px",
                border:
                  "1px solid #e2e8f0",
                borderRadius: "10px",
                resize: "vertical",
                font: "inherit",
              }}
            />

            <label
              style={{
                display: "flex",
                alignItems: "center",
                gap: "10px",
              }}
            >
              <input
                type="checkbox"
                checked={isVisible}
                onChange={(e) =>
                  setIsVisible(
                    e.target.checked
                  )
                }
                style={{
                  width: "auto",
                }}
              />

              Tampilkan paket
            </label>

            <button disabled={saving}>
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
    </AppShell>
  );
}