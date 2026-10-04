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


const PAGE_SUBTITLE =
  "Registry channel/group Payment Bot / OWNER only";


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

  // Covered high-risk channel mutations require a fresh OWNER password.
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
        if (missingOwnerPassword()) {
          setSaving(false);

          return;
        }

        await updatePaymentChannel(
          selected.id,
          {
            ...payload,
            owner_password: ownerPassword,
          }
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
        "Alasan lifecycle minimal "
        + "3 karakter."
      );

      return;
    }

    if (missingOwnerPassword()) {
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
            owner_password: ownerPassword,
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
      setOwnerPassword("");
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
        <AdminContentLoading label="Payment Channels" rows={4} />
      </AppShell>
    );
  }


  const activeCount =
    channels.filter(
      (channel) =>
        channel.status === "active"
    ).length;

  const inactiveCount =
    channels.filter(
      (channel) =>
        channel.status === "inactive"
    ).length;

  const unknownCount =
    channels.length
    - activeCount
    - inactiveCount;

  const publicCount =
    channels.filter(
      (channel) =>
        channel.access_type === "public"
    ).length;


  return (
    <AppShell
      user={user}
      title="Payment Channels"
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
            PAYMENT / CHANNELS
          </p>

          <h1>
            Telegram Channel Registry
          </h1>

          <p className="muted">
            Registry channel/group untuk Payment Bot. Status
            verifikasi dibaca dari backend; mengubah identifier
            Telegram akan mengembalikan status menjadi unknown.
          </p>
        </div>
      </section>


      <section className="inlineStats">
        <div className="inlineStat">
          <span>
            Total Channel
          </span>

          <strong>
            {channels.length}
          </strong>
        </div>

        <div className="inlineStat isSuccess">
          <span>
            Active
          </span>

          <strong>
            {activeCount}
          </strong>
        </div>

        <div className="inlineStat isWarning">
          <span>
            Inactive
          </span>

          <strong>
            {inactiveCount}
          </strong>
        </div>

        <div className="inlineStat">
          <span>
            Unknown
          </span>

          <strong>
            {unknownCount}
          </strong>
        </div>

        <div className="inlineStat">
          <span>
            Public
          </span>

          <strong>
            {publicCount}
          </strong>
        </div>
      </section>


      <div className="noteBox info">
        <strong>
          Registry saja
        </strong>

        <p>
          Perubahan di halaman ini hanya mengubah registry
          PostgreSQL DEV. Tidak ada Telegram API call, transfer
          ownership, penghapusan OWNER_IDS, atau perubahan VPS
          production.
        </p>
      </div>


      <section className="opsLayout">
        <section className="card cardTable">
          <div className="tableToolbar">
            <div className="panelHeading">
              <div>
                <p className="eyebrow">
                  CHANNEL REGISTRY
                </p>

                <h2>
                  Daftar Channel
                </h2>
              </div>
            </div>

            <div className="tableToolbarRight">
              <span className="panelMeta">
                {channels.length} channel
              </span>

              <button
                onClick={resetForm}
                type="button"
              >
                + Channel Baru
              </button>
            </div>
          </div>

          <div className="dataTableWrap">
            <table className="dataTable">
              <thead>
                <tr>
                  <th>
                    Channel
                  </th>

                  <th>
                    Purpose
                  </th>

                  <th>
                    Access
                  </th>

                  <th>
                    Chat ID
                  </th>

                  <th>
                    Username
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
                {channels.length === 0 && (
                  <tr>
                    <td colSpan={7}>
                      <div className="emptyState">
                        <strong>
                          Belum ada channel.
                        </strong>

                        <span>
                          Daftarkan channel/group Telegram
                          agar bisa dipakai sebagai target
                          broadcast dan tujuan materi.
                        </span>
                      </div>
                    </td>
                  </tr>
                )}

                {channels.map(
                  (channel) => (
                    <tr
                      className={
                        selected?.id ===
                          channel.id
                          ? "isSelected"
                          : channel.status ===
                              "inactive"
                            ? "isQuiet"
                            : undefined
                      }
                      key={channel.id}
                    >
                      <td>
                        <strong>
                          {channel.name}
                        </strong>

                        <small>
                          ID {channel.id} ·{" "}
                          {dateTime(
                            channel.last_checked_at
                          )}
                        </small>
                      </td>

                      <td>
                        <span className="pill tableBadge">
                          {channel.purpose}
                        </span>
                      </td>

                      <td>
                        <span className="breakable">
                          {channel.access_type}
                        </span>
                      </td>

                      <td className="mono">
                        {channel.chat_id
                          ?? "-"}
                      </td>

                      <td>
                        {channel.username
                          ? (
                              <span className="mono breakable">
                                {channel.username.startsWith("@")
                                  ? channel.username
                                  : `@${channel.username}`}
                              </span>
                            )
                          : (
                              <span className="muted">
                                -
                              </span>
                            )}
                      </td>

                      <td>
                        <span
                          className={`pill tableBadge ${
                            statusClass(
                              channel.status
                            )
                          }`}
                        >
                          {channel.status}
                        </span>
                      </td>

                      <td>
                        <div className="botActions">
                          <button
                            className="secondaryButton smallButton"
                            onClick={() =>
                              selectChannel(
                                channel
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
                Dipilih: Channel #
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
                  ? "EDIT CHANNEL"
                  : "CREATE CHANNEL"}
              </p>

              <h2>
                {mode === "edit"
                  ? `Edit Channel #${selected?.id}`
                  : "Tambah Channel"}
              </h2>
            </div>
          </div>

          {selected && (
            <div className="noteBox warning">
              <strong>
                Status verifikasi saat ini:{" "}
                {selected.status}
              </strong>

              <p>
                Mengubah identifier Telegram akan
                mengembalikan status menjadi unknown.
              </p>
            </div>
          )}

          <form
            className="adminForm adminFormDense"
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
              placeholder="Contoh: Channel Testimoni"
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

            <p className="fieldHint">
              Public: disarankan username + link. Private:
              disarankan chat ID + invite link.
            </p>

            <label>
              Telegram Chat ID
            </label>

            <input
              className="monoField"
              type="number"
              value={chatId}
              onChange={(e) =>
                setChatId(
                  e.target.value
                )
              }
              placeholder="-1001234567890"
            />

            <label>
              Username
            </label>

            <input
              className="monoField"
              value={username}
              onChange={(e) =>
                setUsername(
                  e.target.value
                )
              }
              placeholder="tanpa @ juga boleh"
            />

            <label>
              Invite / Public Link
            </label>

            <input
              className="monoField"
              value={link}
              onChange={(e) =>
                setLink(
                  e.target.value
                )
              }
              placeholder="https://t.me/..."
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

            <label htmlFor="channel-owner-password">
              Password OWNER saat ini
            </label>

            <input
              autoComplete="current-password"
              id="channel-owner-password"
              onChange={(e) =>
                setOwnerPassword(
                  e.target.value
                )
              }
              type="password"
              value={ownerPassword}
            />

            <p className="fieldHint">
              Wajib untuk memperbarui channel dan
              mengubah lifecycle. Field
              dikosongkan setelah setiap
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
                    : "Tambah Channel"}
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

          {mode === "edit" && selected && (
            <div className="dangerZone">
              <p className="fieldHint">
                Retire membutuhkan channel tidak terikat
                paket/runtime aktif. Channel inactive tidak
                dapat diikat ulang atau diubah identitasnya
                sebelum reactivate/reverify. Retire tidak
                otomatis mengeluarkan user Telegram yang
                sudah terikat.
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
              />

              <div className="formActions">
                <button
                  type="button"
                  className="dangerButton smallButton"
                  disabled={
                    lifecycleBusy
                    || ownerPassword.length === 0
                  }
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
                  className="secondaryButton smallButton"
                  disabled={
                    lifecycleBusy
                    || ownerPassword.length === 0
                  }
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

              <button
                type="button"
                className="secondaryButton smallButton"
                disabled
                title="Hard delete disabled; retire channel instead."
                style={{
                  width: "100%",
                }}
              >
                Hapus Permanen (Disabled)
              </button>
            </div>
          )}
        </section>
      </section>
    </AppShell>
  );
}
