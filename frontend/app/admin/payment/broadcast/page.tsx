"use client";

import { FormEvent, useEffect, useState } from "react";

import { useRouter } from "next/navigation";

import { AdminContentLoading } from "@/components/admin-content-loading";

import { AppShell } from "@/components/app-shell";

import { Select } from "@/components/select";

import { AuthUser, getMe } from "@/lib/api";

import {
  BroadcastMediaType,
  BroadcastTemplate,
  createBroadcastTemplate,
  getBroadcastTemplates,
  updateBroadcastTemplate,
} from "@/lib/broadcast-templates";


const PAGE_SUBTITLE =
  "Payment Broadcast Templates / OWNER only";


export default function BroadcastPage() {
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
    templates,
    setTemplates,
  ] =
    useState<BroadcastTemplate[]>(
      []
    );

  const [
    selected,
    setSelected,
  ] =
    useState<BroadcastTemplate | null>(
      null
    );

  const [
    mode,
    setMode,
  ] =
    useState<"create" | "edit">(
      "create"
    );

  const [name, setName] =
    useState("");

  const [
    mediaType,
    setMediaType,
  ] =
    useState<BroadcastMediaType>(
      "text"
    );

  const [
    fileId,
    setFileId,
  ] =
    useState("");

  const [
    caption,
    setCaption,
  ] =
    useState("");

  const [
    buttonText,
    setButtonText,
  ] =
    useState("");

  const [
    buttonUrl,
    setButtonUrl,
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

  // Covered high-risk template mutation requires a fresh OWNER password.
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


  async function loadTemplates() {
    const response =
      await getBroadcastTemplates();

    setTemplates(
      response.data
    );
  }


  function resetForm() {
    setSelected(null);
    setMode("create");

    setName("");
    setMediaType("text");
    setFileId("");
    setCaption("");
    setButtonText("");
    setButtonUrl("");
    setReason("");

    setError("");
    setSuccess("");
  }


  function selectTemplate(
    template: BroadcastTemplate
  ) {
    setSelected(template);
    setMode("edit");

    setName(template.name);
    setMediaType(
      template.media_type
    );

    setFileId(
      template.file_id ?? ""
    );

    setCaption(
      template.caption
    );

    setButtonText(
      template.button_text ?? ""
    );

    setButtonUrl(
      template.button_url ?? ""
    );

    setReason("");
    setError("");
    setSuccess("");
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
          await getBroadcastTemplates();

        if (cancelled) {
          return;
        }

        setTemplates(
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
                + "Broadcast Templates."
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

    setError("");
    setSuccess("");

    if (!name.trim()) {
      setError(
        "Nama template wajib diisi."
      );

      return;
    }

    if (!caption.trim()) {
      setError(
        "Caption wajib diisi."
      );

      return;
    }

    if (
      mediaType !== "text"
      && !fileId.trim()
    ) {
      setError(
        "PHOTO/VIDEO membutuhkan "
        + "Telegram file_id."
      );

      return;
    }

    if (
      Boolean(buttonText.trim())
      !== Boolean(buttonUrl.trim())
    ) {
      setError(
        "Button text dan URL harus "
        + "diisi berpasangan."
      );

      return;
    }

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
      const payload = {
        name:
          name.trim(),

        media_type:
          mediaType,

        file_id:
          mediaType === "text"
            ? null
            : (
                fileId.trim()
                || null
              ),

        caption:
          caption.trim(),

        button_text:
          buttonText.trim()
            || null,

        button_url:
          buttonUrl.trim()
            || null,

        reason:
          reason.trim(),
      };

      if (
        mode === "edit"
        && selected
      ) {
        if (missingOwnerPassword()) {
          setSaving(false);

          return;
        }

        await updateBroadcastTemplate(
          selected.id,
          {
            ...payload,
            owner_password: ownerPassword,
          }
        );

        setSuccess(
          "Template berhasil "
          + "diperbarui."
        );

      } else {
        await createBroadcastTemplate(
          payload
        );

        setSuccess(
          "Template berhasil "
          + "ditambahkan."
        );
      }

      await loadTemplates();

      setSelected(null);
      setMode("create");

      setName("");
      setMediaType("text");
      setFileId("");
      setCaption("");
      setButtonText("");
      setButtonUrl("");
      setReason("");

    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : (
              "Gagal menyimpan "
              + "Broadcast Template."
            )
      );

    } finally {
      if (mode === "edit") {
        setOwnerPassword("");
      }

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
        title="Broadcast"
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
        <AdminContentLoading label="Broadcast Templates" rows={4} />
      </AppShell>
    );
  }


  const textCount =
    templates.filter(
      (template) =>
        template.media_type === "text"
    ).length;

  const photoCount =
    templates.filter(
      (template) =>
        template.media_type === "photo"
    ).length;

  const videoCount =
    templates.filter(
      (template) =>
        template.media_type === "video"
    ).length;


  return (
    <AppShell
      user={user}
      title="Broadcast"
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
            PAYMENT / BROADCAST
          </p>

          <h1>
            Broadcast Templates
          </h1>

          <p className="muted">
            Registry template pesan di PostgreSQL DEV. Pengiriman
            dijalankan dari halaman Broadcast Jobs, bukan dari sini.
          </p>
        </div>
      </section>


      <section className="inlineStats">
        <div className="inlineStat">
          <span>
            Total Template
          </span>

          <strong>
            {templates.length}
          </strong>
        </div>

        <div className="inlineStat">
          <span>
            Text
          </span>

          <strong>
            {textCount}
          </strong>
        </div>

        <div className="inlineStat">
          <span>
            Photo
          </span>

          <strong>
            {photoCount}
          </strong>
        </div>

        <div className="inlineStat">
          <span>
            Video
          </span>

          <strong>
            {videoCount}
          </strong>
        </div>
      </section>


      <div className="noteBox info">
        <strong>
          Template saja, bukan pengiriman
        </strong>

        <p>
          Halaman ini hanya mengelola template di PostgreSQL DEV.
          Belum ada pengiriman broadcast, Telegram API call, atau
          perubahan ke bot/VPS production. Job pengiriman dan aksi
          dispatch dikendalikan di Broadcast Jobs.
        </p>
      </div>


      <section className="opsLayout">
        <section className="card cardTable">
          <div className="tableToolbar">
            <div className="panelHeading">
              <div>
                <p className="eyebrow">
                  TEMPLATE LIBRARY
                </p>

                <h2>
                  Daftar Template
                </h2>
              </div>
            </div>

            <div className="tableToolbarRight">
              <span className="panelMeta">
                {templates.length} template
              </span>

              <button
                onClick={resetForm}
                type="button"
              >
                + Template Baru
              </button>
            </div>
          </div>

          <div className="dataTableWrap">
            <table className="dataTable">
              <thead>
                <tr>
                  <th>
                    Template
                  </th>

                  <th>
                    Media
                  </th>

                  <th>
                    File ID
                  </th>

                  <th>
                    Button
                  </th>

                  <th>
                    Legacy
                  </th>

                  <th>
                    Aksi
                  </th>
                </tr>
              </thead>

              <tbody>
                {templates.length === 0 && (
                  <tr>
                    <td colSpan={6}>
                      <div className="emptyState">
                        <strong>
                          Belum ada template.
                        </strong>

                        <span>
                          Buat template pertama di panel compose
                          agar bisa dipilih saat planning broadcast
                          job.
                        </span>
                      </div>
                    </td>
                  </tr>
                )}

                {templates.map(
                  (template) => (
                    <tr
                      className={
                        selected?.id ===
                          template.id
                          ? "isSelected"
                          : undefined
                      }
                      key={template.id}
                    >
                      <td>
                        <strong>
                          {template.name}
                        </strong>

                        <small>
                          ID {template.id}
                        </small>
                      </td>

                      <td>
                        <span
                          className="pill tableBadge"
                        >
                          {template.media_type}
                        </span>
                      </td>

                      <td>
                        {template.file_id
                          ? (
                              <span
                                className="mono breakable"
                              >
                                {template.file_id}
                              </span>
                            )
                          : (
                              <span className="muted">
                                -
                              </span>
                            )}
                      </td>

                      <td>
                        {template.button_text
                          && template.button_url
                          ? (
                              <span
                                className="breakable"
                              >
                                {template.button_text}
                              </span>
                            )
                          : (
                              <span className="muted">
                                -
                              </span>
                            )}
                      </td>

                      <td className="mono muted">
                        {template.legacy_created_by
                          ?? "-"}
                      </td>

                      <td>
                        <div className="botActions">
                          <button
                            className="secondaryButton smallButton"
                            onClick={() =>
                              selectTemplate(
                                template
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
                Dipilih: Template #
                {selected.id} ·{" "}
                {selected.name}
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
                  ? "EDIT TEMPLATE"
                  : "CREATE TEMPLATE"}
              </p>

              <h2>
                {mode === "edit"
                  ? `Edit Template #${selected?.id}`
                  : "Tambah Template"}
              </h2>
            </div>
          </div>

          {selected && (
            <div className="noteBox">
              <strong>
                Edit mode aktif
              </strong>

              <p>
                Perubahan akan menulis ulang
                template #{selected.id} di
                registry DEV. Semua field
                wajib diisi ulang.
              </p>
            </div>
          )}

          <form
            className="adminForm adminFormDense"
            onSubmit={submit}
          >
            <label>
              Nama Template
            </label>

            <input
              value={name}
              onChange={(e) =>
                setName(
                  e.target.value
                )
              }
              placeholder="Contoh: Reminder VIP"
              required
            />

            <label>
              Media Type
            </label>

            <Select
              value={mediaType}
              onChange={(v) =>
                setMediaType(
                  v === "photo" ? "photo" : v === "video" ? "video" : "text"
                )
              }
              options={[
                { value: "text", label: "Text" },
                { value: "photo", label: "Photo" },
                { value: "video", label: "Video" },
              ]}
            />

            {mediaType !== "text" && (
              <>
                <label>
                  Telegram File ID
                </label>

                <input
                  className="monoField"
                  value={fileId}
                  onChange={(e) =>
                    setFileId(
                      e.target.value
                    )
                  }
                  placeholder="Telegram file_id"
                  required
                />
              </>
            )}

            <label>
              Caption / Message
            </label>

            <textarea
              value={caption}
              onChange={(e) =>
                setCaption(
                  e.target.value
                )
              }
              rows={8}
              required
            />

            <p className="fieldHint">
              Caption disimpan apa adanya di
              template dan disalin ke setiap
              job yang memakainya.
            </p>

            <label>
              Button Text
            </label>

            <input
              value={buttonText}
              onChange={(e) =>
                setButtonText(
                  e.target.value
                )
              }
              placeholder="Opsional"
            />

            <label>
              Button URL
            </label>

            <input
              value={buttonUrl}
              onChange={(e) =>
                setButtonUrl(
                  e.target.value
                )
              }
              placeholder={
                "Opsional, isi bersama "
                + "Button Text"
              }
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
              required
              placeholder={
                "Jangan masukkan token "
                + "atau secret."
              }
            />

            <label htmlFor="broadcast-template-owner-password">
              Password OWNER saat ini
            </label>

            <input
              autoComplete="current-password"
              id="broadcast-template-owner-password"
              onChange={(e) =>
                setOwnerPassword(
                  e.target.value
                )
              }
              type="password"
              value={ownerPassword}
            />

            <p className="fieldHint">
              Wajib untuk memperbarui template.
              Field dikosongkan setelah setiap
              percobaan.
            </p>

            <div className="formActions">
              <button
                disabled={
                  saving
                  || (
                    mode === "edit"
                    && (
                      ownerPassword.length
                      === 0
                    )
                  )
                }
                type="submit"
              >
                {saving
                  ? "Menyimpan..."
                  : mode === "edit"
                    ? "Simpan Perubahan"
                    : "Tambah Template"}
              </button>

              {mode === "edit" && (
                <button
                  className="secondaryButton"
                  onClick={resetForm}
                  type="button"
                >
                  Batal Edit
                </button>
              )}
            </div>
          </form>
        </section>
      </section>
    </AppShell>
  );
}
