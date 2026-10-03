"use client";

import {
  FormEvent,
  useCallback,
  useEffect,
  useState,
} from "react";

import {
  useParams,
  useRouter,
} from "next/navigation";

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
  TelegramAction,
  TelegramTransactionRecoveryResolution,
  cancelTelegramAction,
  getTelegramAction,
  recoverTelegramTransactionAction,
  retryTelegramAction,
} from "@/lib/telegram-actions";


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


export default function TelegramActionDetailPage() {
  const params =
    useParams();

  const router =
    useRouter();

  const actionId =
    Number(
      params.id
    );

  const [
    user,
    setUser,
  ] =
    useState<AuthUser | null>(
      null
    );

  const [
    action,
    setAction,
  ] =
    useState<TelegramAction | null>(
      null
    );

  const [
    loading,
    setLoading,
  ] =
    useState(true);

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

  const [
    submitting,
    setSubmitting,
  ] =
    useState(false);

  const [
    recoveryResolution,
    setRecoveryResolution,
  ] =
    useState<TelegramTransactionRecoveryResolution>(
      "NOT_DELIVERED"
    );

  const [
    recoveryMessageId,
    setRecoveryMessageId,
  ] =
    useState("");

  const [
    recoveryChatId,
    setRecoveryChatId,
  ] =
    useState("");

  const [
    recoveryConfirmation,
    setRecoveryConfirmation,
  ] =
    useState("");

  const [
    recoverySubmitting,
    setRecoverySubmitting,
  ] =
    useState(false);


  const loadAction = useCallback(
    async () => {
      const response =
        await getTelegramAction(
          actionId
        );

      setAction(
        response.data
      );
    },
    [actionId],
  );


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

        await loadAction();

      } catch (e) {
        setError(
          e instanceof Error
            ? e.message
            : "Action tidak ditemukan."
        );

      } finally {
        setLoading(
          false
        );
      }
    }

    bootstrap();
  }, [
    actionId,
    loadAction,
    router,
  ]);


  async function submit(
    e: FormEvent
  ) {
    e.preventDefault();

    if (!action) {
      return;
    }

    const mode =
      action.status ===
      "planned"
        ? "cancel"
        : action.status ===
            "failed"
          ? "retry"
          : null;

    if (!mode) {
      return;
    }

    const required =
      mode === "cancel"
        ? "CANCEL"
        : "RETRY";

    if (
      confirmation !==
      required
    ) {
      setError(
        `Ketik "${required}".`
      );

      return;
    }

    const cleanReason =
      reason.trim();

    if (
      cleanReason.length <
      3
    ) {
      setError(
        "Alasan minimal 3 karakter."
      );

      return;
    }

    setSubmitting(
      true
    );

    try {
      if (
        mode === "cancel"
      ) {
        await cancelTelegramAction(
          action.id,
          cleanReason,
          ownerPassword
        );

        setSuccess(
          "Action berhasil dibatalkan."
        );

      } else {
        await retryTelegramAction(
          action.id,
          cleanReason,
          ownerPassword
        );

        setSuccess(
          "Action berhasil dikembalikan ke planned."
        );
      }

      setReason("");
      setConfirmation("");
      setOwnerPassword("");

      await loadAction();

    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal memproses action."
      );

    } finally {
      setSubmitting(
        false
      );
    }
  }


  function isTransactionDecisionAction(
    value: TelegramAction | null
  ) {
    return (
      value?.bot_key ===
        "payment" &&
      (
        value.action_type ===
          "payment_transaction_approve" ||
        value.action_type ===
          "payment_transaction_reject"
      )
    );
  }


  async function submitRecovery(
    e: FormEvent
  ) {
    e.preventDefault();

    if (!action) {
      return;
    }

    if (recoverySubmitting) {
      return;
    }

    setError("");
    setSuccess("");

    const cleanReason =
      reason.trim();

    if (
      cleanReason.length < 3
    ) {
      setError(
        "Alasan recovery minimal 3 karakter."
      );

      return;
    }

    if (
      recoveryConfirmation !==
      "RECOVER"
    ) {
      setError(
        'Ketik "RECOVER".'
      );

      return;
    }

    let messageId: number | null =
      null;

    let chatId: number | null =
      null;

    if (
      recoveryResolution ===
      "DELIVERED"
    ) {
      messageId = Number(
        recoveryMessageId
      );

      chatId = Number(
        recoveryChatId
      );

      if (
        !Number.isInteger(
          messageId
        ) ||
        messageId <= 0 ||
        !Number.isInteger(
          chatId
        ) ||
        chatId <= 0
      ) {
        setError(
          "DELIVERED membutuhkan telegram_message_id dan telegram_chat_id positif."
        );

        return;
      }
    }

    setRecoverySubmitting(
      true
    );

    try {
      await recoverTelegramTransactionAction(
        action.id,
        {
          resolution:
            recoveryResolution,
          reason:
            cleanReason,
          telegramMessageId:
            messageId,
          telegramChatId:
            chatId,
          ownerPassword,
        }
      );

      setSuccess(
        recoveryResolution ===
          "DELIVERED"
          ? "Recovery DELIVERED dicatat. Finalisasi diklaim tanpa resend."
          : "Recovery NOT_DELIVERED dicatat. Transaksi dikembalikan untuk retry aman."
      );

      setReason("");
      setRecoveryConfirmation("");
      setRecoveryMessageId("");
      setRecoveryChatId("");
      setOwnerPassword("");

      await loadAction();
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal memproses recovery."
      );
    } finally {
      setRecoverySubmitting(
        false
      );
    }
  }


  if (
    loading ||
    !user
  ) {
    return (
      <main className="loadingPage">
        Memuat Telegram Action...
      </main>
    );
  }


  return (
    <AppShell
      user={user}
      title={
        action
          ? `Telegram Action #${action.id}`
          : "Telegram Action"
      }
      subtitle="Outbox detail"
    >
      {error && (
        <div className="errorBox">
          {error}
        </div>
      )}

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
          }}
        >
          {success}
        </div>
      )}

      <button
        className="secondaryButton"
        onClick={() =>
          router.push(
            "/admin/telegram-actions"
          )
        }
      >
        Kembali ke Queue
      </button>


      {action && (
        <>
          <section
            className="statsGrid"
            style={{
              marginTop:
                "20px",
            }}
          >
            <div className="statCard">
              <span>
                Action ID
              </span>

              <strong>
                #{action.id}
              </strong>
            </div>

            <div className="statCard">
              <span>
                Status
              </span>

              <strong>
                {action.status}
              </strong>
            </div>

            <div className="statCard">
              <span>
                Attempts
              </span>

              <strong>
                {
                  action.attempt_count
                }
              </strong>
            </div>

            <div className="statCard">
              <span>
                Bot
              </span>

              <strong>
                {
                  action.bot_key
                }
              </strong>
            </div>
          </section>


          <section className="card dashboardSection">
            <p className="eyebrow">
              ACTION
            </p>

            <h2>
              Informasi Action
            </h2>

            <div className="moduleList">
              <div className="moduleRow">
                <span>
                  Action Type
                </span>

                <strong>
                  {
                    action.action_type
                  }
                </strong>
              </div>

              <div className="moduleRow">
                <span>
                  Membership Action
                </span>

                <strong>
                  {action.membership_action ??
                    "-"}
                </strong>
              </div>

              <div className="moduleRow">
                <span>
                  User ID
                </span>

                <strong>
                  {
                    action.user_id
                  }
                </strong>
              </div>

              <div className="moduleRow">
                <span>
                  Package
                </span>

                <strong>
                  {action.package_name ??
                    (action.package_id
                      ? `#${action.package_id}`
                      : "-")}
                </strong>
              </div>

              <div className="moduleRow">
                <span>
                  Chat ID
                </span>

                <strong>
                  {action.chat_id ??
                    "-"}
                </strong>
              </div>

              <div className="moduleRow">
                <span>
                  Created At
                </span>

                <strong>
                  {dateTime(
                    action.created_at
                  )}
                </strong>
              </div>

              <div className="moduleRow">
                <span>
                  Processed At
                </span>

                <strong>
                  {dateTime(
                    action.processed_at
                  )}
                </strong>
              </div>

              <div className="moduleRow">
                <span>
                  Last Error
                </span>

                <strong>
                  {action.last_error ??
                    "-"}
                </strong>
              </div>
            </div>
          </section>


          <section className="card dashboardSection">
            <p className="eyebrow">
              PAYLOAD
            </p>

            <pre
              style={{
                whiteSpace:
                  "pre-wrap",
                overflowX:
                  "auto",
                padding:
                  "14px",
                background:
                  "#f8fafc",
                borderRadius:
                  "10px",
              }}
            >
              {JSON.stringify(
                action.payload,
                null,
                2
              )}
            </pre>
          </section>


          <section className="card dashboardSection">
            <p className="eyebrow">
              RESULT
            </p>

            <pre
              style={{
                whiteSpace:
                  "pre-wrap",
                overflowX:
                  "auto",
                padding:
                  "14px",
                background:
                  "#f8fafc",
                borderRadius:
                  "10px",
              }}
            >
              {action.result
                ? JSON.stringify(
                    action.result,
                    null,
                    2
                  )
                : "Belum ada result."}
            </pre>
          </section>


          {(action.status ===
            "planned" ||
            action.status ===
              "failed") && (
            <section className="card dashboardSection">
              <p className="eyebrow">
                {action.status ===
                "planned"
                  ? "CANCEL"
                  : "RETRY"}
              </p>

              <h2>
                {action.status ===
                "planned"
                  ? "Cancel Planned Action"
                  : "Retry Failed Action"}
              </h2>

              <form
                className="adminForm"
                onSubmit={
                  submit
                }
              >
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
                />

<label>
                  Password OWNER saat ini
                </label>

                <input
                  type="password"
                  value={ownerPassword}
                  onChange={(e) =>
                    setOwnerPassword(
                      e.target.value
                    )
                  }
                  autoComplete="current-password"
                />

                <label>
                  Ketik{" "}
                  {action.status ===
                  "planned"
                    ? "CANCEL"
                    : "RETRY"}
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
                    action.status ===
                    "planned"
                      ? "CANCEL"
                      : "RETRY"
                  }
                />

                <button
                  disabled={
                    submitting ||
                    ownerPassword.length ===
                      0 ||
                    reason.trim().length <
                      3
                  }
                >
                  {submitting
                    ? "Memproses..."
                    : action.status ===
                        "planned"
                      ? "Cancel Action"
                      : "Retry Action"}
                </button>
              </form>
            </section>
          )}

          {isTransactionDecisionAction(
            action
          ) &&
            action.status ===
              "failed" && (
              <section className="card dashboardSection">
                <p className="eyebrow">
                  TRANSACTION RECOVERY
                </p>

                <h2>
                  Recovery Ambiguous Delivery
                </h2>

                <p className="muted">
                  OWNER only. Recovery tidak
                  mengirim Telegram. DELIVERED
                  mencatat checkpoint final
                  tanpa resend; NOT_DELIVERED
                  mengembalikan transaksi
                  untuk retry aman.
                </p>

                <form
                  className="adminForm"
                  onSubmit={
                    submitRecovery
                  }
                >
                  <label>
                    Resolution
                  </label>

                  <Select
                    value={recoveryResolution}
                    onChange={(v) =>
                      setRecoveryResolution(
                        v === "DELIVERED" ? "DELIVERED" : "NOT_DELIVERED"
                      )
                    }
                    options={[
                      { value: "NOT_DELIVERED", label: "NOT_DELIVERED" },
                      { value: "DELIVERED", label: "DELIVERED" },
                    ]}
                  />

                  {recoveryResolution ===
                    "DELIVERED" && (
                    <>
                      <label>
                        Telegram Message ID
                      </label>

                      <input
                        type="number"
                        value={
                          recoveryMessageId
                        }
                        onChange={(e) =>
                          setRecoveryMessageId(
                            e.target.value
                          )
                        }
                        placeholder="456"
                      />

                      <label>
                        Telegram Chat ID
                      </label>

                      <input
                        type="number"
                        value={
                          recoveryChatId
                        }
                        onChange={(e) =>
                          setRecoveryChatId(
                            e.target.value
                          )
                        }
                        placeholder="123"
                      />

                      <p className="muted">
                        Chat ID harus sama
                        dengan penerima
                        transaksi.
                      </p>
                    </>
                  )}

                  <label>
                    Alasan recovery
                  </label>

                  <textarea
                    rows={4}
                    value={reason}
                    onChange={(e) =>
                      setReason(
                        e.target.value
                      )
                    }
                    placeholder="Minimal 3 karakter."
                  />

                  <label>
                    Password OWNER saat ini
                  </label>

                  <input
                    type="password"
                    value={ownerPassword}
                    onChange={(e) =>
                      setOwnerPassword(
                        e.target.value
                      )
                    }
                    autoComplete="current-password"
                  />

                  <label>
                    Ketik RECOVER
                  </label>

                  <input
                    value={
                      recoveryConfirmation
                    }
                    onChange={(e) =>
                      setRecoveryConfirmation(
                        e.target.value
                      )
                    }
                    placeholder="RECOVER"
                  />

                  <button
                    disabled={
                      recoverySubmitting ||
                      ownerPassword.length ===
                        0 ||
                      reason.trim().length <
                        3 ||
                      recoveryConfirmation !==
                        "RECOVER"
                    }
                  >
                    {recoverySubmitting
                      ? "Memproses..."
                      : "Submit Recovery"}
                  </button>
                </form>
              </section>
            )}
        </>
      )}
    </AppShell>
  );
}
