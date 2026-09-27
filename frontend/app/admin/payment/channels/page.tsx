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
  PaymentChannel,
  PaymentChannelAccessType,
  PaymentChannelPurpose,
  changePaymentChannelLifecycle,
  createPaymentChannel,
  getPaymentChannels,
  updatePaymentChannel,
} from "@/lib/payment-channels";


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


function statusClass(
  status: string
) {
  if (status === "active") {
    return "online";
  }

  if (status === "inactive") {
    return "offline";
  }

  return "degraded";
}


export default function PaymentChannelsPage() {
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
    channels,
    setChannels,
  ] =
    useState<PaymentChannel[]>(
      []
    );

  const [
    selected,
    setSelected,
  ] =
    useState<PaymentChannel | null>(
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
    purpose,
    setPurpose,
  ] =
    useState<PaymentChannelPurpose>(
      "connected"
    );

  const [
    accessType,
    setAccessType,
  ] =
    useState<PaymentChannelAccessType>(
      "private"
    );

  const [
    chatId,
    setChatId,
  ] =
    useState("");

  const [
    username,
    setUsername,
  ] =
    useState("");

  const [
    link,
    setLink,
  ] =
    useState("");

  const [
    reason,
    setReason,
  ] =
    useState("");

  const [
    lifecycleReason,
    setLifecycleReason,
  ] =
    useState("");

  const [
    lifecycleBusy,
    setLifecycleBusy,
  ] =
    useState(false);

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


  async function loadChannels() {
    const response =
      await getPaymentChannels();

    setChannels(
      response.data
    );
  }


  function resetForm() {
    setSelected(null);
    setMode("create");

    setName("");
    setPurpose("connected");
    setAccessType("private");
    setChatId("");
    setUsername("");
    setLink("");
    setReason("");
    setLifecycleReason("");

    setError("");
    setSuccess("");
  }


  function selectChannel(
    channel: PaymentChannel
  ) {
    setSelected(channel);
    setMode("edit");

    setName(channel.name);
    setPurpose(
      channel.purpose
    );
    setAccessType(
      channel.access_type
    );

    setChatId(
      channel.chat_id !== null
        ? String(
            channel.chat_id
          )
        : ""
    );

    setUsername(
      channel.username ?? ""
    );

    setLink(
      channel.link ?? ""
    );

    setReason("");
    setLifecycleReason("");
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
          await getPaymentChannels();

        if (cancelled) {
          return;
        }

        setChannels(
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
                + "Payment Channels."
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
        "Nama channel wajib diisi."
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

    const parsedChatId =
      chatId.trim() === ""
        ? null
        : Number(chatId);

    if (
      parsedChatId !== null
      && !Number.isInteger(
        parsedChatId
      )
    ) {
      setError(
        "Chat ID harus berupa "
        + "angka."
      );

      return;
    }

    if (
      parsedChatId === null
      && !username.trim()
      && !link.trim()
    ) {
      setError(
        "Minimal satu identifier "
        + "Telegram harus diisi."
      );

      return;
    }

    setSaving(true);

    try {
      const payload = {
        name:
          name.trim(),

        purpose,

        access_type:
          accessType,

        chat_id:
          parsedChatId,

        username:
          username.trim()
            || null,

        link:
          link.trim()
            || null,

        reason:
          reason.trim(),
      };

      if (
        mode === "edit"
        && selected
      ) {
        await updatePaymentChannel(
          selected.id,
          payload
        );

        setSuccess(
          "Channel berhasil "
          + "diperbarui."
        );

      } else {
        await createPaymentChannel(
          payload
        );

        setSuccess(
          "Channel berhasil "
          + "ditambahkan."
        );
      }

      await loadChannels();

      setSelected(null);
      setMode("create");

      setName("");
      setPurpose("connected");
      setAccessType("private");
      setChatId("");
      setUsername("");
      setLink("");
      setReason("");
      setLifecycleReason("");

    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : (
              "Gagal menyimpan "
              + "Payment Channel."
            )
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
        "Alasan lifecycle minimal "
        + "3 karakter."
      );

      return;
    }

    setLifecycleBusy(true);

    try {
      const response =
        await changePaymentChannelLifecycle(
          selected.id,
          {
            retired,
            reason:
              lifecycleReason.trim(),
          }
        );

      await loadChannels();

      setSelected((current) =>
        current
          ? {
              ...current,
              status:
                response.data.status,
            }
          : current
      );

      setSuccess(
        response.data.changed
          ? retired
            ? "Channel di-retire."
            : "Channel diaktifkan kembali."
          : "Tidak ada perubahan lifecycle."
      );
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : (
              "Gagal mengubah "
              + "lifecycle channel."
            )
      );
    } finally {
      setLifecycleBusy(false);
    }
  }


  if (
    loading
    || !user
  ) {
    return (
      <AppShell
        user={user}
        title="Payment Channels"
        subtitle={
          "Registry channel/group "
          + "Payment Bot / OWNER only"
        }
      >
        {error && (
          <div className="errorBox">
            {error}
          </div>
        )}
        <AdminContentLoading label="Payment Channels" rows={4} />
      </AppShell>
    );
  }


  return (
    <AppShell
      user={user}
      title="Payment Channels"
      subtitle={
        "Registry channel/group "
        + "Payment Bot / OWNER only"
      }
    >
      <section
        className="card dashboardSection"
      >
        <p className="eyebrow">
          SAFE REGISTRY
        </p>

        <h2>
          Telegram Channel Registry
        </h2>

        <p className="muted">
          Perubahan di halaman ini
          hanya mengubah registry
          PostgreSQL DEV.
        </p>

        <p className="muted">
          Tidak ada Telegram API call,
          transfer ownership,
          penghapusan OWNER_IDS,
          atau perubahan VPS production.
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
            CHANNEL REGISTRY
          </p>

          <h2>
            Daftar Channel
          </h2>

          <button
            className="secondaryButton"
            onClick={resetForm}
            style={{
              marginBottom: "14px",
            }}
          >
            + Tambah Channel
          </button>

          <div className="moduleList">
            {channels.length === 0 && (
              <div className="moduleRow">
                <span className="muted">
                  Belum ada channel.
                </span>
              </div>
            )}

            {channels.map(
              (channel) => (
                <div
                  className="moduleRow"
                  key={channel.id}
                >
                  <div>
                    <strong>
                      {channel.name}
                    </strong>

                    <span>
                      {channel.purpose}
                      {" / "}
                      {channel.access_type}
                    </span>

                    <span>
                      Chat ID:{" "}
                      {channel.chat_id
                        ?? "-"}
                    </span>

                    <span>
                      Username:{" "}
                      {channel.username
                        ? (
                            channel.username.startsWith("@")
                              ? channel.username
                              : `@${channel.username}`
                          )
                        : "-"}
                    </span>

                    <span>
                      Last checked:{" "}
                      {dateTime(
                        channel.last_checked_at
                      )}
                    </span>
                  </div>

                  <div className="botActions">
                    <span
                      className={`pill ${statusClass(
                        channel.status
                      )}`}
                    >
                      {channel.status}
                    </span>

                    <button
                      className={
                        "secondaryButton "
                        + "smallButton"
                      }
                      onClick={() =>
                        selectChannel(
                          channel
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
              ? "EDIT CHANNEL"
              : "CREATE CHANNEL"}
          </p>

          <h2>
            {mode === "edit"
              ? `Edit Channel #${selected?.id}`
              : "Tambah Channel"}
          </h2>

          {selected && (
            <p className="muted">
              Status verifikasi saat ini:{" "}
              {selected.status}.
              Mengubah identifier Telegram
              akan mengembalikan status
              menjadi UNKNOWN.
            </p>
          )}

          <form
            className="adminForm"
            onSubmit={submit}
          >
            <label>
              Nama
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
              Purpose
            </label>

            <Select
              value={purpose}
              onChange={(v) =>
                setPurpose(
                  v === "testimonial" ? "testimonial" : "connected"
                )
              }
              options={[
                { value: "connected", label: "Connected" },
                { value: "testimonial", label: "Testimonial" },
              ]}
            />

            <label>
              Access Type
            </label>

            <Select
              value={accessType}
              onChange={(v) =>
                setAccessType(
                  v === "public" ? "public" : "private"
                )
              }
              options={[
                { value: "private", label: "Private" },
                { value: "public", label: "Public" },
              ]}
            />

            <label>
              Telegram Chat ID
            </label>

            <input
              type="number"
              value={chatId}
              onChange={(e) =>
                setChatId(
                  e.target.value
                )
              }
              placeholder={
                "-1001234567890"
              }
            />

            <label>
              Username
            </label>

            <input
              value={username}
              onChange={(e) =>
                setUsername(
                  e.target.value
                )
              }
              placeholder={
                "tanpa @ juga boleh"
              }
            />

            <label>
              Invite / Public Link
            </label>

            <input
              value={link}
              onChange={(e) =>
                setLink(
                  e.target.value
                )
              }
              placeholder={
                "https://t.me/..."
              }
            />

            <p className="muted">
              Public: disarankan
              username + link.
              Private: disarankan
              chat ID + invite link.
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
                : mode === "edit"
                  ? "Simpan Perubahan"
                  : "Tambah Channel"}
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

          {mode === "edit" && selected && (
            <section
              style={{
                marginTop: "18px",
                padding: "14px 16px",
                border:
                  "1px solid #e2e8f0",
                borderRadius: "10px",
                background: "#f8fafc",
              }}
            >
              <p className="eyebrow">
                CHANNEL LIFECYCLE
              </p>

              <p className="muted">
                Status saat ini:{" "}
                {selected.status}.
                Retire membutuhkan channel tidak
                terikat paket/runtime aktif.
                Channel inactive tidak dapat diikat
                ulang atau diubah identitasnya
                sebelum reactivate/reverify.
                Retire tidak otomatis mengeluarkan
                user Telegram yang sudah terikat.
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
                placeholder={
                  "Minimal 3 karakter, "
                  + "tanpa token/secret."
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
                  disabled={lifecycleBusy}
                  onClick={() =>
                    void changeLifecycle(
                      true
                    )
                  }
                >
                  {lifecycleBusy
                    ? "Memproses..."
                    : "Retire Channel"}
                </button>

                <button
                  type="button"
                  className="secondaryButton"
                  disabled={lifecycleBusy}
                  onClick={() =>
                    void changeLifecycle(
                      false
                    )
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
                  Hard delete disabled; retire channel instead.
                </p>

                <button
                  type="button"
                  className="secondaryButton"
                  disabled
                  title="Hard delete disabled; retire channel instead."
                  style={{
                    width: "100%",
                    marginTop: "10px",
                  }}
                >
                  Hapus Permanen (Disabled)
                </button>
              </div>
            </section>
          )}
        </section>
      </section>
    </AppShell>
  );
}
