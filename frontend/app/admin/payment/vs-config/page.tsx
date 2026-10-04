"use client";

import {
  FormEvent,
  useEffect,
  useState,
} from "react";

import {
  useRouter,
} from "next/navigation";

import {
  AdminContentLoading,
} from "@/components/admin-content-loading";

import {
  AppShell,
} from "@/components/app-shell";

import {
  AuthUser,
  getMe,
} from "@/lib/api";

import {
  PaymentVsConfig,
  getPaymentVsConfigs,
  updatePaymentVsConfig,
} from "@/lib/payment-vs-config";


const PAGE_SUBTITLE =
  "Legacy Payment VCS config / OWNER only";


function prettyJson(
  value: unknown[]
) {
  return JSON.stringify(
    value,
    null,
    2
  );
}


function dateTime(
  value: string | null
) {
  if (!value) {
    return "-";
  }

  return new Date(
    value
  ).toLocaleString(
    "id-ID"
  );
}


export default function PaymentVsConfigPage() {
  const router =
    useRouter();

  const [
    user,
    setUser,
  ] =
    useState<AuthUser | null>(
      null
    );

  const [
    configs,
    setConfigs,
  ] =
    useState<PaymentVsConfig[]>(
      []
    );

  const [
    selected,
    setSelected,
  ] =
    useState<PaymentVsConfig | null>(
      null
    );

  const [
    caption,
    setCaption,
  ] =
    useState("");

  const [
    imageFileId,
    setImageFileId,
  ] =
    useState("");

  const [
    pricesJson,
    setPricesJson,
  ] =
    useState("[]");

  const [
    reason,
    setReason,
  ] =
    useState("");

  const [
    loading,
    setLoading,
  ] =
    useState(true);

  const [
    saving,
    setSaving,
  ] =
    useState(false);

  // Covered high-risk VS config mutation requires a fresh OWNER password.
  const [
    ownerPassword,
    setOwnerPassword,
  ] =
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

  const [
    error,
    setError,
  ] =
    useState("");

  const [
    success,
    setSuccess,
  ] =
    useState("");


  function fillForm(
    config: PaymentVsConfig
  ) {
    setSelected(config);
    setCaption(config.caption);

    setImageFileId(
      config.image_file_id
    );

    setPricesJson(
      prettyJson(
        config.prices
      )
    );

    setReason("");
    setError("");
    setSuccess("");
  }


  async function reloadConfigs(
    keepId?: number
  ) {
    const response =
      await getPaymentVsConfigs();

    setConfigs(
      response.data
    );

    if (
      response.data.length === 0
    ) {
      setSelected(null);
      return;
    }

    const next =
      (
        keepId !== undefined
          ? response.data.find(
              (config) =>
                config.legacy_admin_id
                === keepId
            )
          : null
      )
      ?? response.data[0];

    fillForm(next);
  }


  useEffect(() => {
    let cancelled = false;

    async function bootstrap() {
      try {
        const me =
          await getMe();

        if (cancelled) {
          return;
        }

        if (
          me.data.role !==
          "OWNER"
        ) {
          router.replace(
            "/admin/payment"
          );

          return;
        }

        setUser(
          me.data
        );

        const response =
          await getPaymentVsConfigs();

        if (cancelled) {
          return;
        }

        setConfigs(
          response.data
        );

        if (
          response.data.length > 0
        ) {
          fillForm(
            response.data[0]
          );
        }

      } catch (e) {
        if (cancelled) {
          return;
        }

        setError(
          e instanceof Error
            ? e.message
            : (
                "Gagal memuat "
                + "VCS Config."
              )
        );

      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    bootstrap();

    return () => {
      cancelled = true;
    };
  }, [router]);


  async function submit(
    e: FormEvent
  ) {
    e.preventDefault();

    if (!selected) {
      return;
    }

    setError("");
    setSuccess("");

    if (
      reason.trim().length < 3
    ) {
      setError(
        "Alasan perubahan minimal "
        + "3 karakter."
      );

      return;
    }

    let parsedPrices: unknown;

    try {
      parsedPrices = JSON.parse(
        pricesJson
      );

    } catch {
      setError(
        "Prices JSON tidak valid."
      );

      return;
    }

    if (
      !Array.isArray(
        parsedPrices
      )
    ) {
      setError(
        "Prices JSON harus berupa array/list."
      );

      return;
    }

    if (missingOwnerPassword()) {
      return;
    }

    setSaving(true);

    try {
      const response =
        await updatePaymentVsConfig(
          selected.legacy_admin_id,
          {
            caption:
              caption.trim(),

            image_file_id:
              imageFileId.trim(),

            prices:
              parsedPrices,

            reason:
              reason.trim(),

            owner_password:
              ownerPassword,
          }
        );

      setSuccess(
        "VCS Config berhasil "
        + "diperbarui."
      );

      await reloadConfigs(
        response.data
          .legacy_admin_id
      );

    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : (
              "Gagal menyimpan "
              + "VCS Config."
            )
      );

    } finally {
      setOwnerPassword("");
      setSaving(false);
    }
  }


  if (
    loading
    || !user
  ) {
    return (
      <AppShell
        user={user}
        title="VCS Config"
        subtitle={PAGE_SUBTITLE}
      >
        {error && (
          <div
            className="errorBox"
            role="alert"
          >
            {error}
          </div>
        )}
        <AdminContentLoading label="VCS Config" rows={4} />
      </AppShell>
    );
  }


  return (
    <AppShell
      user={user}
      title="VCS Config"
      subtitle={PAGE_SUBTITLE}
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
            PAYMENT / VCS CONFIG
          </p>

          <h1>
            VCS Config
          </h1>

          <p className="muted">
            Konfigurasi VCS legacy yang sudah
            dimigrasikan ke PostgreSQL DEV. Legacy
            Admin ID adalah referensi historis bot
            lama dan tidak dipetakan ke Web
            Admin/Owner.
          </p>
        </div>
      </section>


      <div className="noteBox info">
        <strong>
          Safe legacy control plane
        </strong>

        <p>
          Tidak ada Telegram API call, perubahan
          OWNER_IDS, atau perubahan VPS
          production dari halaman ini.
        </p>
      </div>


      <section className="opsLayout">
        <section className="card cardTable">
          <div className="tableToolbar">
            <div className="panelHeading">
              <div>
                <p className="eyebrow">
                  CONFIG REGISTRY
                </p>

                <h2>
                  Daftar Config
                </h2>
              </div>
            </div>

            <span className="panelMeta">
              {configs.length} config
            </span>
          </div>

          <div className="dataTableWrap">
            <table className="dataTable">
              <thead>
                <tr>
                  <th>
                    Legacy Admin
                  </th>

                  <th>
                    Price Entries
                  </th>

                  <th>
                    Image
                  </th>

                  <th>
                    Legacy Updated
                  </th>

                  <th>
                    Aksi
                  </th>
                </tr>
              </thead>

              <tbody>
                {configs.length === 0 && (
                  <tr>
                    <td colSpan={5}>
                      <div className="emptyState">
                        <strong>
                          VCS Config tidak ditemukan.
                        </strong>

                        <span>
                          Tidak ada konfigurasi
                          legacy yang bisa diedit dari
                          halaman ini.
                        </span>
                      </div>
                    </td>
                  </tr>
                )}

                {configs.map(
                  (config) => (
                    <tr
                      className={
                        selected?.legacy_admin_id ===
                          config.legacy_admin_id
                          ? "isSelected"
                          : undefined
                      }
                      key={
                        config.legacy_admin_id
                      }
                    >
                      <td>
                        <strong>
                          Legacy Admin #
                          {config.legacy_admin_id}
                        </strong>
                      </td>

                      <td data-align="right">
                        {config.prices.length}
                      </td>

                      <td>
                        {config.image_file_id
                          ? (
                              <span
                                className="mono breakable"
                              >
                                {config.image_file_id}
                              </span>
                            )
                          : (
                              <span className="muted">
                                -
                              </span>
                            )}
                      </td>

                      <td>
                        {dateTime(
                          config.legacy_updated_at
                        )}
                      </td>

                      <td>
                        <div className="botActions">
                          <button
                            className="secondaryButton smallButton"
                            onClick={() =>
                              fillForm(
                                config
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
        </section>


        <section className="card cardDense">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">
                EDIT CONFIG
              </p>

              <h2>
                {selected
                  ? `Legacy Admin #${selected.legacy_admin_id}`
                  : "Legacy Admin"}
              </h2>
            </div>
          </div>

          {!selected ? (
            <div className="emptyState">
              <strong>
                Pilih VCS Config.
              </strong>

              <span>
                Daftar config di samping dapat
                dipilih untuk diedit.
              </span>
            </div>
          ) : (
            <>
              <div className="moduleList">
                <div className="moduleRow">
                  <span>
                    Legacy Admin ID
                  </span>

                  <strong className="mono">
                    {selected.legacy_admin_id}
                  </strong>
                </div>

                <div className="moduleRow">
                  <span>
                    Price Entries
                  </span>

                  <strong>
                    {selected.prices.length}
                  </strong>
                </div>

                <div className="moduleRow">
                  <span>
                    Legacy Updated
                  </span>

                  <strong>
                    {dateTime(
                      selected.legacy_updated_at
                    )}
                  </strong>
                </div>

                <div className="moduleRow">
                  <span>
                    Web Updated
                  </span>

                  <strong>
                    {dateTime(
                      selected.updated_at
                    )}
                  </strong>
                </div>
              </div>

              <form
                className="adminForm adminFormDense"
                onSubmit={submit}
              >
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
                  rows={6}
                />

                <label>
                  Telegram Image File ID
                </label>

                <input
                  className="monoField"
                  value={imageFileId}
                  onChange={(e) =>
                    setImageFileId(
                      e.target.value
                    )
                  }
                  placeholder={
                    "Boleh kosong."
                  }
                />

                <label>
                  Prices JSON
                </label>

                <textarea
                  className="monoField"
                  value={pricesJson}
                  onChange={(e) =>
                    setPricesJson(
                      e.target.value
                    )
                  }
                  rows={14}
                />

                <div className="noteBox">
                  <strong>
                    Struktur legacy dipertahankan
                  </strong>

                  <p>
                    Root JSON wajib berupa array.
                    Jangan mengubah bentuk entry
                    jika belum memahami fungsi
                    config lama tersebut.
                  </p>
                </div>

                <label>
                  Alasan perubahan
                </label>

                <textarea
                  value={reason}
                  onChange={(e) =>
                    setReason(
                      e.target.value
                    )
                  }
                  rows={3}
                  required
                  placeholder={
                    "Jangan masukkan token "
                    + "atau secret."
                  }
                />

                <label htmlFor="vs-config-owner-password">
                  Password OWNER saat ini
                </label>

                <input
                  autoComplete="current-password"
                  id="vs-config-owner-password"
                  onChange={(e) =>
                    setOwnerPassword(
                      e.target.value
                    )
                  }
                  type="password"
                  value={ownerPassword}
                />

                <p className="fieldHint">
                  Wajib untuk menyimpan perubahan
                  VCS Config. Field dikosongkan
                  setelah setiap percobaan.
                </p>

                <div className="formActions">
                  <button
                    disabled={
                      saving
                      || ownerPassword.length === 0
                    }
                    type="submit"
                  >
                    {saving
                      ? "Menyimpan..."
                      : "Simpan VCS Config"}
                  </button>
                </div>
              </form>
            </>
          )}
        </section>
      </section>
    </AppShell>
  );
}
