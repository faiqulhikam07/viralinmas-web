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
  PaymentSettings,
  getPaymentSettings,
  updatePaymentSettings,
} from "@/lib/payment-settings";


const PAGE_SUBTITLE =
  "Kelola setting operasional Payment Bot - OWNER only";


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


export default function PaymentSettingsPage() {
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
    settings,
    setSettings,
  ] =
    useState<PaymentSettings | null>(
      null
    );

  const [
    maintenanceMode,
    setMaintenanceMode,
  ] =
    useState(false);

  const [
    danaNumber,
    setDanaNumber,
  ] =
    useState("");

  const [
    qrisFileId,
    setQrisFileId,
  ] =
    useState("");

  const [
    bannerFileId,
    setBannerFileId,
  ] =
    useState("");

  const [
    mainCaption,
    setMainCaption,
  ] =
    useState("");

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


  function applySettings(
    data: PaymentSettings
  ) {
    setSettings(data);

    setMaintenanceMode(
      data.maintenance_mode
    );

    setDanaNumber(
      data.dana_number ?? ""
    );

    setQrisFileId(
      data.qris_file_id ?? ""
    );

    setBannerFileId(
      data.banner_file_id ?? ""
    );

    setMainCaption(
      data.main_caption ?? ""
    );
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

      } catch {
        router.replace(
          "/login"
        );

        return;
      }

      try {
        const response =
          await getPaymentSettings();

        if (cancelled) {
          return;
        }

        applySettings(
          response.data
        );

      } catch (e) {
        if (cancelled) {
          return;
        }

        setError(
          e instanceof Error
            ? e.message
            : (
                "Gagal memuat "
                + "Payment Settings."
              )
        );

      } finally {
        if (!cancelled) {
          setLoading(
            false
          );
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

    setSaving(true);

    try {
      const response =
        await updatePaymentSettings({
          maintenance_mode:
            maintenanceMode,

          dana_number:
            danaNumber.trim()
              || null,

          qris_file_id:
            qrisFileId.trim()
              || null,

          banner_file_id:
            bannerFileId.trim()
              || null,

          main_caption:
            mainCaption.trim()
              || null,

          reason:
            reason.trim(),
        });

      applySettings(
        response.data
      );

      setReason("");

      const changed =
        response.meta
          .changed_fields;

      const changedCount =
        Array.isArray(changed)
          ? changed.length
          : 0;

      setSuccess(
        changedCount > 0
          ? (
              `${changedCount} setting `
              + "berhasil diperbarui."
            )
          : "Tidak ada perubahan."
      );

    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : (
              "Gagal menyimpan "
              + "Payment Settings."
            )
      );

    } finally {
      setSaving(false);
    }
  }


  if (
    loading ||
    !user
  ) {
    return (
      <AppShell
        user={user}
        title="Payment Settings"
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
        <AdminContentLoading label="Payment Settings" rows={4} />
      </AppShell>
    );
  }


  return (
    <AppShell
      user={user}
      title="Payment Settings"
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
            PAYMENT / SETTINGS
          </p>

          <h1>
            Payment Settings
          </h1>

          <p className="muted">
            Konfigurasi operasional Payment Bot di
            PostgreSQL DEV. Semua perubahan memerlukan
            alasan dan disimpan lewat satu aksi Simpan.
          </p>
        </div>
      </section>


      {!settings ? (
        <section className="card cardDense">
          <div className="emptyState">
            <strong>
              Settings tidak tersedia
            </strong>

            <span>
              Form dinonaktifkan agar tidak membuat
              konfigurasi baru secara tidak sengaja.
            </span>
          </div>
        </section>
      ) : (
        <>
          <section className="inlineStats">
            <div
              className={`inlineStat ${
                settings.maintenance_mode
                  ? "isDanger"
                  : "isSuccess"
              }`}
            >
              <span>
                Maintenance Mode
              </span>

              <strong>
                {settings.maintenance_mode
                  ? "ON"
                  : "OFF"}
              </strong>
            </div>

            <div className="inlineStat">
              <span>
                DANA Number
              </span>

              <strong>
                {settings.dana_number
                  ? "set"
                  : "-"}
              </strong>
            </div>

            <div className="inlineStat">
              <span>
                QRIS File
              </span>

              <strong>
                {settings.qris_file_id
                  ? "set"
                  : "-"}
              </strong>
            </div>

            <div className="inlineStat">
              <span>
                Banner File
              </span>

              <strong>
                {settings.banner_file_id
                  ? "set"
                  : "-"}
              </strong>
            </div>

            <div className="inlineStat">
              <span>
                Diperbarui
              </span>

              <strong className="isTimestamp">
                {dateTime(
                  settings.updated_at
                )}
              </strong>
            </div>
          </section>


          <div className="noteBox info">
            <strong>
              DEV control plane
            </strong>

            <p>
              Halaman ini hanya mengubah PostgreSQL
              DEV Web. Perubahan belum mengubah
              Payment Bot production SQLite atau
              konfigurasi VPS, dan OWNER_IDS
              production tidak dikelola dari sini.
            </p>
          </div>


          <section className="opsLayout">
            <section className="card cardDense">
              <div className="panelHeading">
                <div>
                  <p className="eyebrow">
                    BOT CONTENT
                  </p>

                  <h2>
                    Konten Payment Bot
                  </h2>
                </div>
              </div>

              <div className="adminForm adminFormDense">
                <label>
                  Main Caption Bot
                </label>

                <textarea
                  value={mainCaption}
                  onChange={(e) =>
                    setMainCaption(
                      e.target.value
                    )
                  }
                  rows={10}
                  maxLength={4096}
                  placeholder={
                    "Caption utama yang "
                    + "ditampilkan Payment Bot"
                  }
                />

                <p className="fieldHint">
                  Dikosongkan untuk menghapus caption
                  tersimpan. Maksimal 4096 karakter.
                </p>
              </div>
            </section>


            <section className="card cardDense">
              <div className="panelHeading">
                <div>
                  <p className="eyebrow">
                    PAYMENT IDENTIFIERS
                  </p>

                  <h2>
                    Identitas Pembayaran
                  </h2>
                </div>
              </div>

              <div className="adminForm adminFormDense">
                <label>
                  DANA Number
                </label>

                <input
                  className="monoField"
                  value={danaNumber}
                  onChange={(e) =>
                    setDanaNumber(
                      e.target.value
                    )
                  }
                  placeholder={
                    "Kosongkan untuk "
                    + "menghapus"
                  }
                />

                <label>
                  QRIS Telegram File ID
                </label>

                <input
                  className="monoField"
                  value={qrisFileId}
                  onChange={(e) =>
                    setQrisFileId(
                      e.target.value
                    )
                  }
                  placeholder={
                    "Telegram file_id"
                  }
                />

                <label>
                  Banner Telegram File ID
                </label>

                <input
                  className="monoField"
                  value={bannerFileId}
                  onChange={(e) =>
                    setBannerFileId(
                      e.target.value
                    )
                  }
                  placeholder={
                    "Telegram file_id"
                  }
                />

                <p className="fieldHint">
                  Field kosong akan dikirim sebagai
                  null dan menghapus nilai tersimpan.
                </p>
              </div>
            </section>
          </section>


          <section className="card cardDense">
            <div className="panelHeading">
              <div>
                <p className="eyebrow">
                  MAINTENANCE
                </p>

                <h2>
                  Mode Operasional
                </h2>
              </div>

              <span className="panelMeta">
                Berpisah dari konten dan
                identitas pembayaran
              </span>
            </div>

            <div className="noteBox danger">
              <strong>
                Maintenance mode
              </strong>

              <p>
                Menghentikan alur pembayaran
                Payment Bot untuk seluruh user.
                Gunakan hanya saat benar-benar
                diperlukan dan cantumkan alasan.
              </p>
            </div>

            <div className="switchRow">
              <label>
                <input
                  type="checkbox"
                  checked={maintenanceMode}
                  onChange={(e) =>
                    setMaintenanceMode(
                      e.target.checked
                    )
                  }
                />

                <span>
                  Maintenance Mode
                </span>
              </label>

              <span
                className={`pill tableBadge ${
                  maintenanceMode
                    ? "red"
                    : "active"
                }`}
              >
                {maintenanceMode
                  ? "ON"
                  : "OFF"}
              </span>
            </div>
          </section>


          <section className="card cardDense">
            <div className="panelHeading">
              <div>
                <p className="eyebrow">
                  SAVE
                </p>

                <h2>
                  Simpan Perubahan
                </h2>
              </div>

              <span className="panelMeta">
                Semua field dikirim
                bersama dalam satu PUT
              </span>
            </div>

            <form
              className="adminForm adminFormDense"
              onSubmit={submit}
            >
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
                placeholder={
                  "Contoh: update QRIS. "
                  + "Jangan masukkan token "
                  + "atau secret."
                }
                required
              />

              <div className="formActions">
                <button
                  disabled={saving}
                  type="submit"
                >
                  {saving
                    ? "Menyimpan..."
                    : "Simpan Settings"}
                </button>
              </div>
            </form>
          </section>
        </>
      )}
    </AppShell>
  );
}
