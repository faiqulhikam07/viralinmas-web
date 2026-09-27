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
        subtitle={
          "Kelola setting operasional "
          + "Payment Bot ? OWNER only"
        }
      >
        {error && (
          <div className="errorBox">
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
      subtitle={
        "Kelola setting operasional "
        + "Payment Bot ? OWNER only"
      }
    >
      <section
        className="card dashboardSection"
      >
        <p className="eyebrow">
          DEV CONTROL PLANE
        </p>

        <h2>
          Production Safety
        </h2>

        <p className="muted">
          Halaman ini saat ini hanya
          mengubah PostgreSQL DEV Web.
          Perubahan belum mengubah
          Payment Bot production SQLite
          atau konfigurasi VPS.
        </p>

        <p className="muted">
          OWNER_IDS production tidak
          dikelola dari halaman ini.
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
          <p className="eyebrow">
            SAVED
          </p>

          <strong>
            {success}
          </strong>
        </section>
      )}

      {!settings ? (
        <section
          className="card dashboardSection"
        >
          <h2>
            Settings tidak tersedia
          </h2>

          <p className="muted">
            Form dinonaktifkan agar
            tidak membuat konfigurasi
            baru secara tidak sengaja.
          </p>
        </section>
      ) : (
        <section
          className="card dashboardSection"
        >
          <p className="eyebrow">
            PAYMENT SETTINGS
          </p>

          <h2>
            Konfigurasi Operasional
          </h2>

          <p className="muted">
            Terakhir diperbarui:{" "}
            {dateTime(
              settings.updated_at
            )}
          </p>

          <form
            className="adminForm"
            onSubmit={submit}
          >
            <label
              style={{
                display: "flex",
                alignItems: "center",
                gap: "10px",
              }}
            >
              <input
                type="checkbox"
                checked={
                  maintenanceMode
                }
                onChange={(e) =>
                  setMaintenanceMode(
                    e.target.checked
                  )
                }
                style={{
                  width: "auto",
                }}
              />

              Maintenance Mode
            </label>

            <label>
              DANA Number
            </label>

            <input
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
              rows={8}
              maxLength={4096}
              placeholder={
                "Caption utama yang "
                + "ditampilkan Payment Bot"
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
              style={{
                width: "100%",
                padding: "12px 13px",
                border:
                  "1px solid #e2e8f0",
                borderRadius: "10px",
                resize: "vertical",
                font: "inherit",
              }}
              required
            />

            <button
              disabled={saving}
            >
              {saving
                ? "Menyimpan..."
                : "Simpan Settings"}
            </button>
          </form>
        </section>
      )}
    </AppShell>
  );
}
