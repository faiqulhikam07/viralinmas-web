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
  AuthUser,
  getMe,
} from "@/lib/api";

import {
  TelegramAction,
  cancelTelegramAction,
  getTelegramAction,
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
    submitting,
    setSubmitting,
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
          cleanReason
        );

        setSuccess(
          "Action berhasil dibatalkan."
        );

      } else {
        await retryTelegramAction(
          action.id,
          cleanReason
        );

        setSuccess(
          "Action berhasil dikembalikan ke planned."
        );
      }

      setReason("");
      setConfirmation("");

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
            "/telegram-actions"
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
        </>
      )}
    </AppShell>
  );
}
