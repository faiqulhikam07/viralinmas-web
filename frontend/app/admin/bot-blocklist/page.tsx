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
  AppShell,
} from "@/components/app-shell";

import {
  AuthUser,
  getMe,
} from "@/lib/api";

import {
  AdminContentLoading,
} from "@/components/admin-content-loading";

import {
  BotBlockStatus,
  blockBotUser,
  getBotBlockStatus,
  unblockBotUser,
} from "@/lib/bot-blocklist";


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


export default function BotBlocklistPage() {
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
    loading,
    setLoading,
  ] =
    useState(true);

  const [
    searching,
    setSearching,
  ] =
    useState(false);

  const [
    submitting,
    setSubmitting,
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

  const [
    userIdInput,
    setUserIdInput,
  ] =
    useState("");

  const [
    selectedUserId,
    setSelectedUserId,
  ] =
    useState<number | null>(
      null
    );

  const [
    blockStatus,
    setBlockStatus,
  ] =
    useState<BotBlockStatus | null>(
      null
    );

  const [
    actionMode,
    setActionMode,
  ] =
    useState<
      "block" |
      "unblock" |
      null
    >(null);

  const [
    username,
    setUsername,
  ] =
    useState("");

  const [
    reason,
    setReason,
  ] =
    useState("");

  const [
    confirmation,
    setConfirmation,
  ] =
    useState("");

  const [
    ownerPassword,
    setOwnerPassword,
  ] =
    useState("");


  useEffect(() => {
    async function bootstrap() {
      try {
        const me =
          await getMe();

        if (
          me.data.role !==
          "OWNER"
        ) {
          router.replace(
            "/"
          );

          return;
        }

        setUser(
          me.data
        );

        const initialUserId =
          new URLSearchParams(
            window.location.search
          ).get("user_id");

        if (initialUserId) {
          const parsedUserId =
            Number(initialUserId);

          if (
            Number.isSafeInteger(parsedUserId) &&
            parsedUserId > 0
          ) {
            setUserIdInput(
              String(parsedUserId)
            );

            try {
              await loadStatus(
                parsedUserId
              );
            } catch (e) {
              setError(
                e instanceof Error
                  ? e.message
                  : "Gagal memuat status blocklist."
              );
            }
          }
        }

      } catch {
        router.replace(
          "/login"
        );

      } finally {
        setLoading(
          false
        );
      }
    }

    bootstrap();
  }, [router]);


  async function loadStatus(
    userId: number
  ) {
    const response =
      await getBotBlockStatus(
        userId
      );

    setBlockStatus(
      response.data
    );

    setSelectedUserId(
      userId
    );

    return response.data;
  }


  function resetActionForm() {
    setActionMode(
      null
    );

    setUsername(
      ""
    );

    setReason(
      ""
    );

    setConfirmation(
      ""
    );

    setOwnerPassword(
      ""
    );
  }


  async function searchUser(
    e: FormEvent
  ) {
    e.preventDefault();

    setError("");
    setSuccess("");

    resetActionForm();

    const raw =
      userIdInput.trim();

    if (
      !/^\d+$/.test(
        raw
      )
    ) {
      setError(
        "Telegram User ID harus berupa angka."
      );

      return;
    }

    const userId =
      Number(
        raw
      );

    if (
      !Number.isSafeInteger(
        userId
      ) ||
      userId <= 0
    ) {
      setError(
        "Telegram User ID tidak valid."
      );

      return;
    }

    setSearching(
      true
    );

    try {
      await loadStatus(
        userId
      );

    } catch (e) {
      setBlockStatus(
        null
      );

      setSelectedUserId(
        null
      );

      setError(
        e instanceof Error
          ? e.message
          : "Gagal memeriksa status user."
      );

    } finally {
      setSearching(
        false
      );
    }
  }


  function openBlockForm() {
    if (
      !blockStatus
    ) {
      return;
    }

    setError("");
    setSuccess("");

    setActionMode(
      "block"
    );

    setUsername(
      blockStatus.record
        ?.username_snapshot ??
        ""
    );

    setReason(
      ""
    );

    setConfirmation(
      ""
    );

    setOwnerPassword(
      ""
    );
  }


  function openUnblockForm() {
    setError("");
    setSuccess("");

    setActionMode(
      "unblock"
    );

    setUsername(
      ""
    );

    setReason(
      ""
    );

    setConfirmation(
      ""
    );

    setOwnerPassword(
      ""
    );
  }


  async function submitAction(
    e: FormEvent
  ) {
    e.preventDefault();

    if (
      !selectedUserId ||
      !actionMode
    ) {
      return;
    }

    const cleanReason =
      reason.trim();

    if (
      cleanReason.length < 3
    ) {
      setError(
        "Alasan minimal 3 karakter."
      );

      return;
    }

    const required =
      actionMode === "block"
        ? "BLOCK"
        : "UNBLOCK";

    if (
      confirmation !==
      required
    ) {
      setError(
        `Ketik "${required}" untuk konfirmasi.`
      );

      return;
    }

    if (
      ownerPassword.length === 0
    ) {
      setError(
        "Password OWNER wajib diisi."
      );

      return;
    }

    setSubmitting(
      true
    );

    setError("");
    setSuccess("");

    try {
      if (
        actionMode ===
        "block"
      ) {
        await blockBotUser({
          userId:
            selectedUserId,

          username:
            username.trim() ||
            null,

          reason:
            cleanReason,

          ownerPassword,
        });

        await loadStatus(
          selectedUserId
        );

        resetActionForm();

        setSuccess(
          `User ${selectedUserId} berhasil diblokir dari Payment Bot.`
        );

      } else {
        await unblockBotUser(
          selectedUserId,
          cleanReason,
          ownerPassword
        );

        await loadStatus(
          selectedUserId
        );

        resetActionForm();

        setSuccess(
          `User ${selectedUserId} berhasil di-unblock dari Payment Bot.`
        );
      }

    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Action gagal diproses."
      );

    } finally {
      setOwnerPassword(
        ""
      );

      setSubmitting(
        false
      );
    }
  }


  const record =
    blockStatus?.record ??
    null;

  const isBlocked =
    blockStatus?.is_blocked ??
    false;


  return (
    <AppShell
      user={user}
      title="Bot Blocklist"
      subtitle="Payment Bot · Telegram User ID enforcement"
    >
      {error && (
        <div className="errorBox">
          {error}
        </div>
      )}

      {(loading || !user) && (
        <AdminContentLoading label="Bot Blocklist" rows={4} />
      )}

      {!loading && user && (
        <>


      {success && (
        <div
          style={{
            padding:
              "13px 15px",
            marginBottom:
              "18px",
            border:
              "1px solid #bbf7d0",
            borderRadius:
              "10px",
            background:
              "#f0fdf4",
            color:
              "#166534",
          }}
        >
          {success}
        </div>
      )}


      <section className="card dashboardSection">
        <p className="eyebrow">
          SEARCH
        </p>

        <h2>
          Cari Telegram User
        </h2>

        <p className="muted">
          Blocklist menggunakan Telegram User ID
          sebagai identitas utama. Username hanya
          disimpan sebagai snapshot.
        </p>

        <form
          className="adminForm"
          onSubmit={
            searchUser
          }
        >
          <label>
            Telegram User ID
          </label>

          <input
            value={
              userIdInput
            }
            onChange={(e) =>
              setUserIdInput(
                e.target.value
              )
            }
            placeholder="990000001"
            inputMode="numeric"
          />

          <button
            disabled={
              searching ||
              !userIdInput.trim()
            }
          >
            {searching
              ? "Memeriksa..."
              : "Cek Status"}
          </button>
        </form>
      </section>


      {blockStatus && (
        <>
          <section className="statsGrid">
            <div className="statCard">
              <span>
                User ID
              </span>

              <strong>
                {
                  blockStatus.user_id
                }
              </strong>
            </div>

            <div className="statCard">
              <span>
                Status
              </span>

              <strong>
                {isBlocked
                  ? "BLOCKED"
                  : "NOT BLOCKED"}
              </strong>
            </div>

            <div className="statCard">
              <span>
                Record
              </span>

              <strong>
                {blockStatus.record_exists
                  ? "EXISTS"
                  : "NONE"}
              </strong>
            </div>
          </section>


          <section className="card dashboardSection">
            <p className="eyebrow">
              BLOCK STATUS
            </p>

            <h2>
              User {
                blockStatus.user_id
              }
            </h2>

            <div className="moduleList">
              <div className="moduleRow">
                <div>
                  <strong>
                    Bot Access
                  </strong>

                  <span>
                    Payment Bot
                  </span>
                </div>

                <div className="botActions">
                  <span
                    className={`pill ${
                      isBlocked
                        ? "offline"
                        : "online"
                    }`}
                  >
                    {isBlocked
                      ? "BLOCKED"
                      : "ALLOWED"}
                  </span>
                </div>
              </div>


              <div className="moduleRow">
                <div>
                  <strong>
                    Username Snapshot
                  </strong>

                  <span>
                    {record
                      ?.username_snapshot
                      ? `@${record.username_snapshot}`
                      : "-"}
                  </span>
                </div>
              </div>


              <div className="moduleRow">
                <div>
                  <strong>
                    Block Reason
                  </strong>

                  <span>
                    {record
                      ?.reason ??
                      "-"}
                  </span>
                </div>
              </div>


              <div className="moduleRow">
                <div>
                  <strong>
                    Blocked At
                  </strong>

                  <span>
                    {dateTime(
                      record
                        ?.blocked_at ??
                        null
                    )}
                  </span>
                </div>
              </div>


              <div className="moduleRow">
                <div>
                  <strong>
                    Unblocked At
                  </strong>

                  <span>
                    {dateTime(
                      record
                        ?.unblocked_at ??
                        null
                    )}
                  </span>
                </div>
              </div>


              <div className="moduleRow">
                <div>
                  <strong>
                    Source
                  </strong>

                  <span>
                    {record
                      ?.source ??
                      "-"}
                  </span>
                </div>
              </div>


              <div className="moduleRow">
                <div>
                  <strong>
                    Last Updated
                  </strong>

                  <span>
                    {dateTime(
                      record
                        ?.updated_at ??
                        null
                    )}
                  </span>
                </div>
              </div>
            </div>


            <div
              style={{
                display:
                  "flex",
                gap:
                  "10px",
                marginTop:
                  "18px",
                flexWrap:
                  "wrap",
              }}
            >
              {!isBlocked && (
                <button
                  onClick={
                    openBlockForm
                  }
                >
                  Block User
                </button>
              )}

              {isBlocked && (
                <button
                  onClick={
                    openUnblockForm
                  }
                >
                  Unblock User
                </button>
              )}

              <button
                className="secondaryButton"
                onClick={async () => {
                  if (
                    !selectedUserId
                  ) {
                    return;
                  }

                  setError("");
                  setSuccess("");

                  setSearching(
                    true
                  );

                  try {
                    await loadStatus(
                      selectedUserId
                    );

                    setSuccess(
                      "Status berhasil diperbarui."
                    );

                  } catch (e) {
                    setError(
                      e instanceof Error
                        ? e.message
                        : "Gagal memperbarui status."
                    );

                  } finally {
                    setSearching(
                      false
                    );
                  }
                }}
                disabled={
                  searching
                }
              >
                {searching
                  ? "Memuat..."
                  : "Refresh Status"}
              </button>
            </div>
          </section>
        </>
      )}


      {blockStatus &&
        actionMode && (
        <section className="card dashboardSection">
          <p className="eyebrow">
            {actionMode ===
            "block"
              ? "BLOCK USER"
              : "UNBLOCK USER"}
          </p>

          <h2>
            {actionMode ===
            "block"
              ? "Block"
              : "Unblock"}{" "}
            User {
              blockStatus.user_id
            }
          </h2>

          <form
            className="adminForm"
            onSubmit={
              submitAction
            }
          >
            {actionMode ===
              "block" && (
              <>
                <label>
                  Username Snapshot
                </label>

                <input
                  value={
                    username
                  }
                  onChange={(e) =>
                    setUsername(
                      e.target.value
                    )
                  }
                  placeholder="@username · opsional"
                />
              </>
            )}

            <label>
              Alasan
            </label>

            <textarea
              rows={4}
              value={
                reason
              }
              onChange={(e) =>
                setReason(
                  e.target.value
                )
              }
              placeholder={
                actionMode ===
                "block"
                  ? "Alasan user diblokir dari Payment Bot"
                  : "Alasan user di-unblock"
              }
            />

            <label>
              Ketik{" "}
              {actionMode ===
              "block"
                ? "BLOCK"
                : "UNBLOCK"}
            </label>

            <input
              value={
                confirmation
              }
              onChange={(e) =>
                setConfirmation(
                  e.target.value
                )
              }
              placeholder={
                actionMode ===
                "block"
                  ? "BLOCK"
                  : "UNBLOCK"
              }
            />

            <label>
              Password OWNER saat ini
            </label>

            <input
              type="password"
              value={
                ownerPassword
              }
              onChange={(e) =>
                setOwnerPassword(
                  e.target.value
                )
              }
              autoComplete="current-password"
            />

            <button
              disabled={
                submitting ||
                reason.trim().length <
                  3 ||
                confirmation !==
                  (actionMode ===
                  "block"
                    ? "BLOCK"
                    : "UNBLOCK") ||
                ownerPassword.length === 0
              }
            >
              {submitting
                ? "Memproses..."
                : actionMode ===
                    "block"
                  ? "Block User"
                  : "Unblock User"}
            </button>

            <button
              type="button"
              className="secondaryButton"
              onClick={
                resetActionForm
              }
              disabled={
                submitting
              }
            >
              Batal
            </button>
          </form>
        </section>
      )}
        </>
      )}
    </AppShell>
  );
}