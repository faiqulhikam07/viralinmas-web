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
  Select,
} from "@/components/select";

import {
  AuthUser,
  getMe,
} from "@/lib/api";

import {
  BroadcastMediaType,
  BroadcastTemplate,
  createBroadcastTemplate,
  getBroadcastTemplates,
  updateBroadcastTemplate,
} from "@/lib/broadcast-templates";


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
        await updateBroadcastTemplate(
          selected.id,
          payload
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
        subtitle={
          "Payment Broadcast Templates "
          + "/ OWNER only"
        }
      >
        {error && (
          <div className="errorBox">
            {error}
          </div>
        )}
        <AdminContentLoading label="Broadcast Templates" rows={4} />
      </AppShell>
    );
  }


  return (
    <AppShell
      user={user}
      title="Broadcast"
      subtitle={
        "Payment Broadcast Templates "
        + "/ OWNER only"
      }
    >
      <section
        className="card dashboardSection"
      >
        <p className="eyebrow">
          TEMPLATE CONTROL PLANE
        </p>

        <h2>
          Broadcast Templates
        </h2>

        <p className="muted">
          Halaman ini hanya mengelola
          template di PostgreSQL DEV.
        </p>

        <p className="muted">
          Belum ada pengiriman broadcast,
          Telegram API call, atau perubahan
          ke bot/VPS production.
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
            TEMPLATE LIBRARY
          </p>

          <h2>
            Daftar Template
          </h2>

          <button
            className="secondaryButton"
            onClick={resetForm}
            style={{
              marginBottom: "14px",
            }}
          >
            + Tambah Template
          </button>

          <div className="moduleList">
            {templates.length === 0 && (
              <div className="moduleRow">
                <span className="muted">
                  Belum ada template.
                </span>
              </div>
            )}

            {templates.map(
              (template) => (
                <div
                  className="moduleRow"
                  key={template.id}
                >
                  <div>
                    <strong>
                      {template.name}
                    </strong>

                    <span>
                      {template.media_type}
                    </span>

                    <span>
                      Media File:{" "}
                      {template.file_id
                        ? "configured"
                        : "-"}
                    </span>

                    <span>
                      Button:{" "}
                      {template.button_text
                        && template.button_url
                        ? "configured"
                        : "-"}
                    </span>

                    <span>
                      Legacy creator:{" "}
                      {template.legacy_created_by
                        ?? "-"}
                    </span>
                  </div>

                  <div className="botActions">
                    <button
                      className={
                        "secondaryButton "
                        + "smallButton"
                      }
                      onClick={() =>
                        selectTemplate(
                          template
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
              ? "EDIT TEMPLATE"
              : "CREATE TEMPLATE"}
          </p>

          <h2>
            {mode === "edit"
              ? `Edit Template #${selected?.id}`
              : "Tambah Template"}
          </h2>

          <form
            className="adminForm"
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
                  value={fileId}
                  onChange={(e) =>
                    setFileId(
                      e.target.value
                    )
                  }
                  placeholder={
                    "Telegram file_id"
                  }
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
              Button Text
            </label>

            <input
              value={buttonText}
              onChange={(e) =>
                setButtonText(
                  e.target.value
                )
              }
              placeholder={
                "Opsional"
              }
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
                : mode === "edit"
                  ? "Simpan Perubahan"
                  : "Tambah Template"}
            </button>
          </form>

          {mode === "edit" && (
            <button
              className="secondaryButton"
              onClick={resetForm}
              style={{
                marginTop: "10px",
                width: "100%",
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
