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
  PaymentSupportTicket,
  SupportTicketAction,
  SupportTicketStatus,
  closeSupportTicket,
  getSupportTicket,
  getSupportTickets,
  newSupportRequestId,
  reopenSupportTicket,
  replySupportTicket,
} from "@/lib/payment-support";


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


const PAGE_SIZE = 20;


function statusClass(
  value: string
) {
  if (value === "open") {
    return "degraded";
  }

  if (value === "replied") {
    return "online";
  }

  return "offline";
}


export default function SupportInboxPage() {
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
    tickets,
    setTickets,
  ] =
    useState<
      PaymentSupportTicket[]
    >([]);

  const [
    selected,
    setSelected,
  ] =
    useState<
      PaymentSupportTicket | null
    >(null);

  const [
    statusFilter,
    setStatusFilter,
  ] =
    useState<
      SupportTicketStatus | ""
    >("");

  const [
    searchInput,
    setSearchInput,
  ] =
    useState("");

  const [
    activeSearch,
    setActiveSearch,
  ] =
    useState("");

  const [
    total,
    setTotal,
  ] =
    useState(0);


  const [
    offset,
    setOffset,
  ] =
    useState(0);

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
    replyMessage,
    setReplyMessage,
  ] = useState("");

  const [
    actionBusy,
    setActionBusy,
  ] = useState<
    "reply" | "close" | "reopen" | null
  >(null);

  const [
    actionError,
    setActionError,
  ] = useState("");

  const [
    lastAction,
    setLastAction,
  ] = useState<SupportTicketAction | null>(
    null
  );

  const [
    closeConfirm,
    setCloseConfirm,
  ] = useState("");

  const [
    reopenConfirm,
    setReopenConfirm,
  ] = useState("");


  async function loadTickets(
    status: (
      SupportTicketStatus | ""
    ),
    search: string,
    nextOffset: number = 0
  ) {
    const response =
      await getSupportTickets({
        status:
          status || undefined,
        q:
          search || undefined,
        limit: PAGE_SIZE,
        offset: nextOffset,
      });

    setTickets(
      response.data
    );


    setOffset(
      nextOffset
    );

    setTotal(
      Number(
        response.meta.total
        ?? response.data.length
      )
    );

    if (
      response.data.length === 0
    ) {
      setSelected(null);
      return;
    }

    const currentExists =
      selected
      && response.data.some(
        (ticket) =>
          ticket.id
          === selected.id
      );

    if (!currentExists) {
      setSelected(
        response.data[0]
      );
    }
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
          me.data.role !== "OWNER"
          && me.data.role !== "ADMIN"
        ) {
          router.replace(
            "/admin/payment"
          );

          return;
        }

        setUser(
          me.data
        );

        const response =
          await getSupportTickets({
            limit: PAGE_SIZE,
            offset: 0,
          });

        if (cancelled) {
          return;
        }

        setTickets(
          response.data
        );

        setTotal(
          Number(
            response.meta.total
            ?? response.data.length
          )
        );

        if (
          response.data.length > 0
        ) {
          setSelected(
            response.data[0]
          );
        }

      } catch (e) {
        if (cancelled) {
          return;
        }

        setError(
          e instanceof Error
            ? e.message
            : (
                "Gagal memuat "
                + "Support Inbox."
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


  async function applyFilters(
    e?: FormEvent
  ) {
    e?.preventDefault();

    setError("");

    const search =
      searchInput.trim();

    setActiveSearch(
      search
    );

    try {
      await loadTickets(
        statusFilter,
        search,
        0
      );

    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal memfilter inbox."
      );
    }
  }


  async function resetFilters() {
    setStatusFilter("");
    setSearchInput("");
    setActiveSearch("");
    setError("");

    try {
      await loadTickets(
        "",
        "",
        0
      );

    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal memuat inbox."
      );
    }
  }


  async function changePage(
    nextOffset: number
  ) {
    setError("");

    try {
      await loadTickets(
        statusFilter,
        activeSearch,
        nextOffset
      );

    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal membuka halaman inbox."
      );
    }
  }


  async function selectTicket(
    ticket: PaymentSupportTicket
  ) {
    setError("");
    setActionError("");
    setLastAction(null);
    setReplyMessage("");
    setCloseConfirm("");
    setReopenConfirm("");

    try {
      const response =
        await getSupportTicket(
          ticket.id
        );

      setSelected(
        response.data
      );

    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal membuka ticket."
      );
    }
  }

  async function refreshSelected(
    ticketId: number
  ) {
    const response =
      await getSupportTicket(
        ticketId
      );
    setSelected(response.data);
    await loadTickets(
      statusFilter,
      activeSearch,
      offset
    );
  }

  async function submitReply(
    e: FormEvent
  ) {
    e.preventDefault();
    if (!selected) return;
    setActionError("");
    setLastAction(null);
    const clean =
      replyMessage.trim();
    if (!clean) {
      setActionError(
        "Balasan wajib diisi."
      );
      return;
    }
    setActionBusy("reply");
    try {
      const response =
        await replySupportTicket(
          selected.id,
          {
            request_id:
              newSupportRequestId(
                selected.id,
                "reply"
              ),
            message: clean,
          }
        );
      setLastAction(
        response.data
      );
      setReplyMessage("");
      await refreshSelected(
        selected.id
      );
    } catch (e) {
      setActionError(
        e instanceof Error
          ? e.message
          : "Reply gagal."
      );
    } finally {
      setActionBusy(null);
    }
  }

  async function submitClose() {
    if (!selected) return;
    setActionError("");
    setLastAction(null);
    if (
      closeConfirm !== "CLOSE"
    ) {
      setActionError(
        'Ketik "CLOSE" untuk konfirmasi.'
      );
      return;
    }
    setActionBusy("close");
    try {
      const response =
        await closeSupportTicket(
          selected.id,
          {
            request_id:
              newSupportRequestId(
                selected.id,
                "close"
              ),
          }
        );
      setLastAction(
        response.data
      );
      setCloseConfirm("");
      await refreshSelected(
        selected.id
      );
    } catch (e) {
      setActionError(
        e instanceof Error
          ? e.message
          : "Close gagal."
      );
    } finally {
      setActionBusy(null);
    }
  }

  async function submitReopen() {
    if (!selected) return;
    setActionError("");
    setLastAction(null);
    if (
      reopenConfirm !==
      "REOPEN"
    ) {
      setActionError(
        'Ketik "REOPEN" untuk konfirmasi.'
      );
      return;
    }
    setActionBusy("reopen");
    try {
      const response =
        await reopenSupportTicket(
          selected.id,
          {
            request_id:
              newSupportRequestId(
                selected.id,
                "reopen"
              ),
          }
        );
      setLastAction(
        response.data
      );
      setReopenConfirm("");
      await refreshSelected(
        selected.id
      );
    } catch (e) {
      setActionError(
        e instanceof Error
          ? e.message
          : "Reopen gagal."
      );
    } finally {
      setActionBusy(null);
    }
  }


  if (
    loading
    || !user
  ) {
    return (
      <AppShell
        user={user}
        title="Support Inbox"
        subtitle={
          "Payment support history "
          + "/ OWNER + ADMIN"
        }
      >
        {error && (
          <div className="errorBox">
            {error}
          </div>
        )}
        <AdminContentLoading label="Support Inbox" rows={4} />
      </AppShell>
    );
  }


  return (
    <AppShell
      user={user}
      title="Support Inbox"
      subtitle={
        "Payment support history "
        + "/ OWNER + ADMIN"
      }
    >
      <section
        className="card dashboardSection"
      >
        <p className="eyebrow">
          OWNER OPERATIONS
        </p>

        <h2>
          Payment Support Inbox
        </h2>

        <p className="muted">
          OWNER dapat reply / close /
          reopen. Mutasi diantrikan
          sebagai Telegram action
          (planned), bukan pengiriman
          langsung dari browser.
        </p>

        <p className="muted">
          Status queued berbeda dengan
          delivered. Lihat Telegram
          Actions untuk status eksekusi
          worker.
        </p>
      </section>

      {error && (
        <div className="errorBox">
          {error}
        </div>
      )}

      <section
        className="card dashboardSection"
      >
        <form
          className="adminForm"
          onSubmit={applyFilters}
        >
          <label>
            Search
          </label>

          <input
            value={searchInput}
            onChange={(e) =>
              setSearchInput(
                e.target.value
              )
            }
            placeholder={
              "User ID, nama, username, "
              + "topic, atau message"
            }
          />

          <label>
            Status
          </label>

          <Select
            value={statusFilter}
            onChange={(v) =>
              setStatusFilter(
                v === "open" ? "open" : v === "replied" ? "replied" : v === "closed" ? "closed" : ""
              )
            }
            options={[
              { value: "", label: "Semua Status" },
              { value: "open", label: "Open" },
              { value: "replied", label: "Replied" },
              { value: "closed", label: "Closed" },
            ]}
          />

          <button>
            Terapkan Filter
          </button>
        </form>

        <button
          className="secondaryButton"
          onClick={resetFilters}
          style={{
            marginTop: "10px",
          }}
        >
          Reset Filter
        </button>

        <p
          className="muted"
          style={{
            marginTop: "12px",
          }}
        >
          Total: {total}
          {activeSearch
            ? ` / search: "${activeSearch}"`
            : ""}
        </p>
      </section>

      <section className="grid">
        <section className="card">
          <p className="eyebrow">
            INBOX
          </p>

          <h2>
            Daftar Ticket
          </h2>

          <div className="moduleList">
            {tickets.length === 0 && (
              <div className="moduleRow">
                <span className="muted">
                  Ticket tidak ditemukan.
                </span>
              </div>
            )}

            {tickets.map(
              (ticket) => (
                <div
                  className="moduleRow"
                  key={ticket.id}
                >
                  <div>
                    <strong>
                      #{ticket.id}
                      {" - "}
                      {ticket.topic}
                    </strong>

                    <span>
                      {ticket.first_name}
                      {ticket.username
                        ? (
                            ` / @${ticket.username
                              .replace(
                                /^@/,
                                ""
                              )}`
                          )
                        : ""}
                    </span>

                    <span>
                      User ID:{" "}
                      {ticket.user_id}
                    </span>

                    <span>
                      {dateTime(
                        ticket.created_at
                      )}
                    </span>
                  </div>

                  <div className="botActions">
                    <span
                      className={`pill ${statusClass(
                        ticket.status
                      )}`}
                    >
                      {ticket.status}
                    </span>

                    <button
                      className={
                        "secondaryButton "
                        + "smallButton"
                      }
                      onClick={() =>
                        selectTicket(
                          ticket
                        )
                      }
                    >
                      Buka
                    </button>
                  </div>
                </div>
              )
            )}
          </div>

          <div
            style={{
              display: "flex",
              gap: "10px",
              marginTop: "14px",
              alignItems: "center",
            }}
          >
            <button
              className="secondaryButton"
              disabled={offset === 0}
              onClick={() =>
                changePage(
                  Math.max(
                    0,
                    offset - PAGE_SIZE
                  )
                )
              }
            >
              Sebelumnya
            </button>

            <span className="muted">
              {total === 0
                ? "0 ticket"
                : `${offset + 1}-${Math.min(
                    offset + tickets.length,
                    total
                  )} dari ${total}`}
            </span>

            <button
              className="secondaryButton"
              disabled={
                offset + PAGE_SIZE >= total
              }
              onClick={() =>
                changePage(
                  offset + PAGE_SIZE
                )
              }
            >
              Berikutnya
            </button>
          </div>
        </section>

        <section className="card">
          <p className="eyebrow">
            TICKET DETAIL
          </p>

          {!selected ? (
            <p className="muted">
              Pilih ticket dari inbox.
            </p>
          ) : (
            <>
              <h2>
                Ticket #{selected.id}
              </h2>

              <div className="moduleList">
                <div className="moduleRow">
                  <div>
                    <strong>
                      User
                    </strong>

                    <span>
                      {selected.first_name}
                    </span>

                    <span>
                      Username:{" "}
                      {selected.username
                        ? (
                            `@${selected.username
                              .replace(
                                /^@/,
                                ""
                              )}`
                          )
                        : "-"}
                    </span>

                    <span>
                      User ID:{" "}
                      {selected.user_id}
                    </span>
                  </div>
                </div>

                <div className="moduleRow">
                  <div>
                    <strong>
                      Topic
                    </strong>

                    <span>
                      {selected.topic}
                    </span>
                  </div>
                </div>

                <div className="moduleRow">
                  <div>
                    <strong>
                      Message
                    </strong>

                    <span
                      style={{
                        whiteSpace:
                          "pre-wrap",
                      }}
                    >
                      {selected.message}
                    </span>
                  </div>
                </div>

                <div className="moduleRow">
                  <div>
                    <strong>
                      Status
                    </strong>

                    <span>
                      {selected.status}
                    </span>

                    <span>
                      Created:{" "}
                      {dateTime(
                        selected.created_at
                      )}
                    </span>

                    <span>
                      Replied:{" "}
                      {dateTime(
                        selected.replied_at
                      )}
                    </span>

                    <span>
                      Legacy owner message refs:{" "}
                      {
                        selected
                          .legacy_owner_message_count
                      }
                    </span>
                  </div>
                </div>
              </div>

              {actionError && (
                <div
                  className="errorBox"
                  style={{
                    marginTop:
                      "12px",
                  }}
                >
                  {actionError}
                </div>
              )}

              {lastAction && (
                <div
                  className="moduleList"
                  style={{
                    marginTop:
                      "12px",
                  }}
                >
                  <div className="moduleRow">
                    <span>
                      Hasil aksi
                    </span>

                    <strong>
                      {lastAction.replayed
                        ? "replay (sudah ada)"
                        : "queued"}
                    </strong>
                  </div>

                  {lastAction.action && (
                    <div className="moduleRow">
                      <span>
                        Telegram action
                      </span>

                      <strong>
                        #
                        {
                          lastAction
                            .action.id
                        }{" "}
                        /{" "}
                        {
                          lastAction
                            .action
                            .status
                        }
                      </strong>
                    </div>
                  )}

                  {!lastAction.action && (
                    <div className="moduleRow">
                      <span>
                        Telegram action
                      </span>

                      <strong>
                        tanpa outbox
                        (reopen lokal)
                      </strong>
                    </div>
                  )}
                </div>
              )}

              {user &&
                user.role ===
                  "OWNER" && (
                  <>
                    <form
                      className="adminForm"
                      onSubmit={
                        submitReply
                      }
                      style={{
                        marginTop:
                          "14px",
                      }}
                    >
                      <label>
                        Balas Ticket
                        (OWNER)
                      </label>

                      <textarea
                        value={
                          replyMessage
                        }
                        onChange={(
                          e
                        ) =>
                          setReplyMessage(
                            e.target
                              .value
                          )
                        }
                        placeholder="Tulis balasan owner..."
                        rows={4}
                        maxLength={
                          3900
                        }
                        style={{
                          width:
                            "100%",
                          padding:
                            "12px 13px",
                          border:
                            "1px solid #e2e8f0",
                          borderRadius:
                            "10px",
                          resize:
                            "vertical",
                          font:
                            "inherit",
                        }}
                      />

                      <button
                        disabled={
                          actionBusy !==
                            null ||
                          !replyMessage.trim()
                        }
                      >
                        {actionBusy ===
                        "reply"
                          ? "Mengantrikan..."
                          : "Kirim Balasan"}
                      </button>

                      <p
                        className="muted"
                        style={{
                          margin: 0,
                        }}
                      >
                        Balasan diantrikan
                        sebagai planned
                        Telegram action.
                        Bukan bukti
                        delivered.
                      </p>
                    </form>

                    {selected.status !==
                      "closed" && (
                      <div
                        style={{
                          marginTop:
                            "14px",
                          padding:
                            "14px",
                          border:
                            "1px solid #fecaca",
                          borderRadius:
                            "10px",
                          background:
                            "#fef2f2",
                        }}
                      >
                        <strong>
                          Close Ticket
                        </strong>

                        <input
                          value={
                            closeConfirm
                          }
                          onChange={(
                            e
                          ) =>
                            setCloseConfirm(
                              e.target
                                .value
                            )
                          }
                          placeholder="CLOSE"
                          autoComplete="off"
                          style={{
                            marginTop:
                              "10px",
                            width:
                              "100%",
                            padding:
                              "10px 12px",
                            border:
                              "1px solid #e2e8f0",
                            borderRadius:
                              "8px",
                          }}
                        />

                        <button
                          className="secondaryButton"
                          disabled={
                            actionBusy !==
                              null ||
                            closeConfirm !==
                              "CLOSE"
                          }
                          onClick={
                            submitClose
                          }
                          style={{
                            marginTop:
                              "10px",
                          }}
                        >
                          {actionBusy ===
                          "close"
                            ? "Memproses..."
                            : "Close Ticket"}
                        </button>
                      </div>
                    )}

                    {selected.status ===
                      "closed" && (
                      <div
                        style={{
                          marginTop:
                            "14px",
                          padding:
                            "14px",
                          border:
                            "1px solid #bbf7d0",
                          borderRadius:
                            "10px",
                          background:
                            "#f0fdf4",
                        }}
                      >
                        <strong>
                          Reopen Ticket
                        </strong>

                        <input
                          value={
                            reopenConfirm
                          }
                          onChange={(
                            e
                          ) =>
                            setReopenConfirm(
                              e.target
                                .value
                            )
                          }
                          placeholder="REOPEN"
                          autoComplete="off"
                          style={{
                            marginTop:
                              "10px",
                            width:
                              "100%",
                            padding:
                              "10px 12px",
                            border:
                              "1px solid #e2e8f0",
                            borderRadius:
                              "8px",
                          }}
                        />

                        <button
                          className="secondaryButton"
                          disabled={
                            actionBusy !==
                              null ||
                            reopenConfirm !==
                              "REOPEN"
                          }
                          onClick={
                            submitReopen
                          }
                          style={{
                            marginTop:
                              "10px",
                          }}
                        >
                          {actionBusy ===
                          "reopen"
                            ? "Memproses..."
                            : "Reopen Ticket"}
                        </button>
                      </div>
                    )}
                  </>
                )}

              <Link
                className="secondaryButton"
                href={
                  `/admin/payment/users/${selected.user_id}`
                }
                style={{
                  display:
                    "inline-block",
                  marginTop: "14px",
                }}
              >
                Buka User Detail
              </Link>
            </>
          )}
        </section>
      </section>
    </AppShell>
  );
}
