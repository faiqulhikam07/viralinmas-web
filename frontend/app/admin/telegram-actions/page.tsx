"use client";

import {
  FormEvent,
  useEffect,
  useState,
} from "react";

import Link from "next/link";

import {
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
  TelegramActionList,
  TelegramActionSummary,
  cancelTelegramAction,
  getTelegramActions,
  getTelegramActionSummary,
  retryTelegramAction,
} from "@/lib/telegram-actions";


const PAGE_SIZE = 20;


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
  if (
    status === "completed"
  ) {
    return "online";
  }

  if (
    status === "planned" ||
    status === "processing"
  ) {
    return "degraded";
  }

  return "offline";
}


export default function TelegramActionsPage() {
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
    summary,
    setSummary,
  ] =
    useState<TelegramActionSummary | null>(
      null
    );

  const [
    list,
    setList,
  ] =
    useState<TelegramActionList | null>(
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
    statusFilter,
    setStatusFilter,
  ] =
    useState("");

  const [
    actionFilter,
    setActionFilter,
  ] =
    useState("");

  const [
    userIdFilter,
    setUserIdFilter,
  ] =
    useState("");

  const [
    page,
    setPage,
  ] =
    useState(1);

  const [
    actionTarget,
    setActionTarget,
  ] =
    useState<TelegramAction | null>(
      null
    );

  const [
    actionMode,
    setActionMode,
  ] =
    useState<
      "cancel" |
      "retry" |
      null
    >(null);

  const [
    ownerPassword,
    setOwnerPassword,
  ] =
    useState("");

  const [
    actionReason,
    setActionReason,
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


  async function loadData(
    targetPage = page
  ) {
    const [
      summaryResponse,
      listResponse,
    ] =
      await Promise.all([
        getTelegramActionSummary(),

        getTelegramActions({
          status:
            statusFilter ||
            undefined,

          membershipAction:
            actionFilter ||
            undefined,

          userId:
            userIdFilter.trim() ||
            undefined,

          page:
            targetPage,

          pageSize:
            PAGE_SIZE,
        }),
      ]);

    setSummary(
      summaryResponse.data
    );

    setList(
      listResponse.data
    );
  }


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

        const searchParams =
          new URLSearchParams(
            window.location.search
          );

        const initialUserId =
          searchParams.get(
            "user_id"
          );

        const validUserId =
          initialUserId &&
          /^\d+$/.test(
            initialUserId
          ) &&
          Number(
            initialUserId
          ) > 0
            ? initialUserId
            : "";

        if (validUserId) {
          setUserIdFilter(
            validUserId
          );
        }

        const [
          summaryResponse,
          listResponse,
        ] =
          await Promise.all([
            getTelegramActionSummary(),

            getTelegramActions({
              page: 1,
              pageSize:
                PAGE_SIZE,

              userId:
                validUserId ||
                undefined,
            }),
          ]);

        setSummary(
          summaryResponse.data
        );

        setList(
          listResponse.data
        );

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


  async function applyFilter(
    e: FormEvent
  ) {
    e.preventDefault();

    setError("");
    setSuccess("");

    setPage(
      1
    );

    try {
      await loadData(
        1
      );

    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal memuat Telegram Actions."
      );
    }
  }


  async function changePage(
    newPage: number
  ) {
    setPage(
      newPage
    );

    try {
      await loadData(
        newPage
      );

    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal memuat halaman."
      );
    }
  }


  function openAction(
    action: TelegramAction,
    mode:
      | "cancel"
      | "retry"
  ) {
    setActionTarget(
      action
    );

    setActionMode(
      mode
    );

    setActionReason(
      ""
    );

    setConfirmation(
      ""
    );

    setError("");
    setSuccess("");
  }


  function closeAction() {
    setActionTarget(
      null
    );

    setActionMode(
      null
    );

    setActionReason(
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
      !actionTarget ||
      !actionMode
    ) {
      return;
    }

    const required =
      actionMode === "cancel"
        ? "CANCEL"
        : "RETRY";

    if (
      confirmation !==
      required
    ) {
      setError(
        `Ketik "${required}" untuk konfirmasi.`
      );

      return;
    }

    const reason =
      actionReason.trim();

    if (
      reason.length < 3
    ) {
      setError(
        "Alasan minimal 3 karakter."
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
        actionMode === "cancel"
      ) {
        await cancelTelegramAction(
          actionTarget.id,
          reason,
          ownerPassword
        );

        setSuccess(
          "Planned action berhasil dibatalkan."
        );

      } else {
        await retryTelegramAction(
          actionTarget.id,
          reason,
          ownerPassword
        );

        setSuccess(
          "Failed action berhasil dikembalikan ke planned."
        );
      }

      closeAction();

      await loadData(
        page
      );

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


  if (
    loading ||
    !user ||
    !summary ||
    !list
  ) {
    return (
      <main className="loadingPage">
        Memuat Telegram Actions...
      </main>
    );
  }


  return (
    <AppShell
      user={user}
      title="Telegram Actions"
      subtitle="Outbox queue · worker foundation"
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
            color:
              "#166534",
          }}
        >
          {success}
        </div>
      )}


      <section className="statsGrid">
        {[
          [
            "Total",
            summary.total,
          ],
          [
            "Planned",
            summary.planned,
          ],
          [
            "Processing",
            summary.processing,
          ],
          [
            "Completed",
            summary.completed,
          ],
          [
            "Failed",
            summary.failed,
          ],
          [
            "Cancelled",
            summary.cancelled,
          ],
        ].map(
          ([label, value]) => (
            <div
              className="statCard"
              key={
                String(
                  label
                )
              }
            >
              <span>
                {label}
              </span>

              <strong>
                {value}
              </strong>
            </div>
          )
        )}
      </section>


      <section className="card dashboardSection">
        <p className="eyebrow">
          FILTER
        </p>

        <h2>
          Telegram Action Queue
        </h2>

        <form
          className="adminForm"
          onSubmit={
            applyFilter
          }
        >
          <label>
            Status
          </label>

          <Select
            value={statusFilter}
            onChange={setStatusFilter}
            options={[
              { value: "", label: "Semua" },
              { value: "planned", label: "Planned" },
              { value: "processing", label: "Processing" },
              { value: "completed", label: "Completed" },
              { value: "failed", label: "Failed" },
              { value: "cancelled", label: "Cancelled" },
            ]}
          />


          <label>
            Membership Action
          </label>

          <Select
            value={actionFilter}
            onChange={setActionFilter}
            options={[
              { value: "", label: "Semua" },
              { value: "revoke", label: "Revoke" },
              { value: "restore", label: "Restore" },
            ]}
          />


          <label>
            User ID
          </label>

          <input
            value={
              userIdFilter
            }
            onChange={(e) =>
              setUserIdFilter(
                e.target.value
              )
            }
            placeholder="990000001"
          />

          <button>
            Terapkan Filter
          </button>
        </form>
      </section>


      <section className="card dashboardSection">
        <p className="eyebrow">
          OUTBOX
        </p>

        <h2>
          {list.total} Actions
        </h2>

        <div className="moduleList">
          {list.items.length ===
            0 && (
            <div className="moduleRow">
              <span className="muted">
                Tidak ada Telegram action.
              </span>
            </div>
          )}

          {list.items.map(
            (action) => (
              <div
                className="moduleRow"
                key={
                  action.id
                }
              >
                <div>
                  <strong>
                    #{action.id} ·{" "}
                    {
                      action.action_type
                    }
                  </strong>

                  <span>
                    User{" "}
                    {
                      action.user_id
                    }{" "}
                    · Bot{" "}
                    {
                      action.bot_key
                    }
                  </span>

                  <span>
                    Package:{" "}
                    {action.package_name ??
                      (action.package_id
                        ? `#${action.package_id}`
                        : "-")}
                  </span>

                  <span>
                    Membership:{" "}
                    {action.membership_action ??
                      "-"}
                  </span>

                  <span>
                    Attempts:{" "}
                    {
                      action.attempt_count
                    }
                  </span>

                  <span>
                    Created:{" "}
                    {dateTime(
                      action.created_at
                    )}
                  </span>

                  {action.last_error && (
                    <span>
                      Error:{" "}
                      {
                        action.last_error
                      }
                    </span>
                  )}
                </div>

                <div className="botActions">
                  <span
                    className={`pill ${statusClass(
                      action.status
                    )}`}
                  >
                    {
                      action.status
                    }
                  </span>

                  <Link
                    href={
                      `/admin/telegram-actions/${action.id}`
                    }
                    className="secondaryButton smallButton"
                  >
                    Detail
                  </Link>

                  {action.status ===
                    "planned" && (
                    <button
                      className="secondaryButton smallButton"
                      onClick={() =>
                        openAction(
                          action,
                          "cancel"
                        )
                      }
                    >
                      Cancel
                    </button>
                  )}

                  {action.status ===
                    "failed" && (
                    <button
                      className="secondaryButton smallButton"
                      onClick={() =>
                        openAction(
                          action,
                          "retry"
                        )
                      }
                    >
                      Retry
                    </button>
                  )}
                </div>
              </div>
            )
          )}
        </div>


        <div
          style={{
            display:
              "flex",
            gap:
              "10px",
            marginTop:
              "18px",
            alignItems:
              "center",
          }}
        >
          <button
            className="secondaryButton"
            disabled={
              page <= 1
            }
            onClick={() =>
              changePage(
                page - 1
              )
            }
          >
            Previous
          </button>

          <span>
            Page{" "}
            {
              list.page
            }{" "}
            /{" "}
            {Math.max(
              list.total_pages,
              1
            )}
          </span>

          <button
            className="secondaryButton"
            disabled={
              list.total_pages ===
                0 ||
              page >=
                list.total_pages
            }
            onClick={() =>
              changePage(
                page + 1
              )
            }
          >
            Next
          </button>
        </div>
      </section>


      {actionTarget &&
        actionMode && (
        <section className="card dashboardSection">
          <p className="eyebrow">
            {actionMode ===
            "cancel"
              ? "CANCEL ACTION"
              : "RETRY ACTION"}
          </p>

          <h2>
            {actionMode ===
            "cancel"
              ? "Cancel"
              : "Retry"}{" "}
            Action #
            {
              actionTarget.id
            }
          </h2>

          <form
            className="adminForm"
            onSubmit={
              submitAction
            }
          >
            <label>
              Alasan
            </label>

            <textarea
              rows={4}
              value={
                actionReason
              }
              onChange={(e) =>
                setActionReason(
                  e.target.value
                )
              }
              placeholder={
                actionMode ===
                "cancel"
                  ? "Alasan pembatalan"
                  : "Alasan retry"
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

            <label>
              Ketik{" "}
              {actionMode ===
              "cancel"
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
                actionMode ===
                "cancel"
                  ? "CANCEL"
                  : "RETRY"
              }
            />

            <button
              disabled={
                submitting ||
                ownerPassword.length ===
                  0 ||
                actionReason.trim().length <
                  3 ||
                confirmation !==
                  (actionMode ===
                  "cancel"
                    ? "CANCEL"
                    : "RETRY")
              }
            >
              {submitting
                ? "Memproses..."
                : actionMode ===
                    "cancel"
                  ? "Cancel Planned Action"
                  : "Retry Failed Action"}
            </button>

            <button
              type="button"
              className="secondaryButton"
              onClick={
                closeAction
              }
            >
              Tutup
            </button>
          </form>
        </section>
      )}
    </AppShell>
  );
}