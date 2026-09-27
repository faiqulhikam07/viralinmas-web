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
          me.data.role !== "OWNER"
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
        subtitle={
          "Legacy Payment VCS config "
          + "/ OWNER only"
        }
      >
        {error && (
          <div className="errorBox">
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
      subtitle={
        "Legacy Payment VCS config "
        + "/ OWNER only"
      }
    >
      <section
        className="card dashboardSection"
      >
        <p className="eyebrow">
          SAFE LEGACY CONTROL PLANE
        </p>

        <h2>
          Payment VCS Config
        </h2>

        <p className="muted">
          Mengelola konfigurasi VCS
          legacy yang sudah dimigrasikan
          ke PostgreSQL DEV.
        </p>

        <p className="muted">
          Legacy Admin ID adalah referensi
          historis bot lama dan tidak
          dipetakan ke Web Admin/Owner.
        </p>

        <p className="muted">
          Tidak ada Telegram API call,
          perubahan OWNER_IDS, atau
          perubahan VPS production.
        </p>
      </section>

      {error && (
        <div className="errorBox">
          {error}
        </div>
      )}

      {success && (
        <section
          className="card dashboardSection"
        >
          <strong>
            {success}
          </strong>
        </section>
      )}

      <section className="grid">
        <section className="card">
          <p className="eyebrow">
            CONFIG REGISTRY
          </p>

          <h2>
            Daftar Config
          </h2>

          <div className="moduleList">
            {configs.length === 0 && (
              <div className="moduleRow">
                <span className="muted">
                  VCS Config tidak ditemukan.
                </span>
              </div>
            )}

            {configs.map(
              (config) => (
                <div
                  className="moduleRow"
                  key={
                    config.legacy_admin_id
                  }
                >
                  <div>
                    <strong>
                      Legacy Admin ID:{" "}
                      {config.legacy_admin_id}
                    </strong>

                    <span>
                      Price entries:{" "}
                      {config.prices.length}
                    </span>

                    <span>
                      Image:{" "}
                      {config.image_file_id
                        ? "configured"
                        : "-"}
                    </span>

                    <span>
                      Legacy updated:{" "}
                      {dateTime(
                        config
                          .legacy_updated_at
                      )}
                    </span>
                  </div>

                  <div className="botActions">
                    <button
                      className={
                        "secondaryButton "
                        + "smallButton"
                      }
                      onClick={() =>
                        fillForm(
                          config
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
            EDIT CONFIG
          </p>

          {!selected ? (
            <p className="muted">
              Pilih VCS Config.
            </p>
          ) : (
            <>
              <h2>
                Legacy Admin{" "}
                #{selected.legacy_admin_id}
              </h2>

              <form
                className="adminForm"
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

                <label>
                  Telegram Image File ID
                </label>

                <input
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
                  value={pricesJson}
                  onChange={(e) =>
                    setPricesJson(
                      e.target.value
                    )
                  }
                  rows={14}
                  style={{
                    width: "100%",
                    padding: "12px 13px",
                    border:
                      "1px solid #e2e8f0",
                    borderRadius: "10px",
                    resize: "vertical",
                    fontFamily:
                      "monospace",
                  }}
                />

                <p className="muted">
                  Struktur legacy dipertahankan.
                  Root JSON wajib berupa array.
                  Jangan mengubah bentuk entry
                  jika belum memahami fungsi
                  config lama tersebut.
                </p>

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

                <button
                  disabled={saving}
                >
                  {saving
                    ? "Menyimpan..."
                    : "Simpan VCS Config"}
                </button>
              </form>
            </>
          )}
        </section>
      </section>
    </AppShell>
  );
}
