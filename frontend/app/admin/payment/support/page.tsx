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

  return "neutral";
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

  // Covered high-risk support mutations require a fresh OWNER password.
  const [
    ownerPassword,
    setOwnerPassword,
  ] = useState("");

  function missingOwnerPassword(): boolean {
    if (ownerPassword.length > 0) {
      return false;
    }
    setActionError(
      "Password OWNER wajib diisi."
    );
    return true;
  }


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
    if (missingOwnerPassword()) return;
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
            owner_password: ownerPassword,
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
      setOwnerPassword("");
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
    if (missingOwnerPassword()) return;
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
            owner_password: ownerPassword,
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
      setOwnerPassword("");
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
    if (missingOwnerPassword()) return;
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
            owner_password: ownerPassword,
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
      setOwnerPassword("");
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
          <div className="errorBox" role="alert">
            {error}
          </div>
        )}
        <AdminContentLoading label="Support Inbox" rows={4} />
      </AppShell>
    );
  }


  const openCount = tickets.filter(
    (ticket) => ticket.status === "open"
  ).length;
  const repliedCount = tickets.filter(
    (ticket) => ticket.status === "replied"
  ).length;
  const closedCount = tickets.filter(
    (ticket) => ticket.status === "closed"
  ).length;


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
        <div className="errorBox" role="alert">
          {error}
        </div>
      )}

      <section className="pageHeaderRow">
        <div>
          <p className="eyebrow">PAYMENT / SUPPORT</p>
          <h1>Support Inbox</h1>
          <p className="muted">
            Triage tiket support pembayaran. OWNER dapat reply / close / reopen;
            mutasi diantrikan sebagai Telegram action (planned).
          </p>
        </div>
      </section>

      <section className="inlineStats">
        <div className="inlineStat">
          <span>Total</span>
          <strong>{total}</strong>
        </div>
        <div className="inlineStat isWarning">
          <span>Open</span>
          <strong>{openCount}</strong>
        </div>
        <div className="inlineStat isSuccess">
          <span>Replied</span>
          <strong>{repliedCount}</strong>
        </div>
        <div className="inlineStat">
          <span>Closed</span>
          <strong>{closedCount}</strong>
        </div>
      </section>

      <div className="noteBox info">
        Status <strong>queued</strong> berbeda dengan <strong>delivered</strong>.
        Balasan disimpan sebagai Telegram action (planned), bukan pengiriman
        langsung dari browser. Lihat Telegram Actions untuk status eksekusi
        worker.
      </div>

      <section className="opsLayout">
        <section className="card cardTable">
          <div className="tableToolbar">
            <div className="panelHeading">
              <div>
                <p className="eyebrow">INBOX</p>
                <h2>Daftar Ticket</h2>
              </div>
              <span className="panelMeta">{total} ticket</span>
            </div>

            <form className="toolbarForm" onSubmit={applyFilters}>
              <label className="toolbarField">
                <span>Search</span>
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
              </label>

              <label className="toolbarField">
                <span>Status</span>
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
              </label>

              <button type="submit">
                Terapkan Filter
              </button>

              <button
                type="button"
                className="secondaryButton"
                onClick={resetFilters}
              >
                Reset
              </button>
            </form>
          </div>

          <div className="dataTableWrap">
            <table className="dataTable">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Topic</th>
                  <th>User</th>
                  <th>Dibuat</th>
                  <th>Status</th>
                  <th>Aksi</th>
                </tr>
              </thead>

              <tbody>
                {tickets.length === 0 && (
                  <tr>
                    <td colSpan={6}>
                      <div className="emptyState">
                        <strong>Ticket tidak ditemukan.</strong>
                        <span>
                          {activeSearch
                            ? `Tidak ada hasil untuk "${activeSearch}".`
                            : "Belum ada ticket pada filter ini."}
                        </span>
                      </div>
                    </td>
                  </tr>
                )}

                {tickets.map(
                  (ticket) => (
                    <tr
                      className={
                        selected?.id === ticket.id
                          ? "isSelected"
                          : ticket.status === "closed"
                            ? "isQuiet"
                            : undefined
                      }
                      key={ticket.id}
                    >
                      <td className="mono muted">
                        #{ticket.id}
                      </td>

                      <td>
                        <strong>{ticket.topic}</strong>
                      </td>

                      <td>
                        <strong>
                          {ticket.first_name ?? "-"}
                        </strong>
                        <small>
                          {ticket.username
                            ? `@${ticket.username.replace(/^@/, "")}`
                            : `User ID: ${ticket.user_id}`}
                        </small>
                      </td>

                      <td className="muted">
                        {dateTime(ticket.created_at)}
                      </td>

                      <td>
                        <span
                          className={`pill tableBadge ${statusClass(
                            ticket.status
                          )}`}
                        >
                          {ticket.status}
                        </span>
                      </td>

                      <td>
                        <div className="botActions">
                          <button
                            className="secondaryButton smallButton"
                            onClick={() =>
                              selectTicket(
                                ticket
                              )
                            }
                            type="button"
                          >
                            Buka
                          </button>
                        </div>
                      </td>
                    </tr>
                  )
                )}
              </tbody>
            </table>
          </div>

          <div className="tableFooter">
            <button
              className="secondaryButton smallButton"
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

            <span>
              {total === 0
                ? "0 ticket"
                : `${offset + 1}-${Math.min(
                    offset + tickets.length,
                    total
                  )} dari ${total}`}
            </span>

            <button
              className="secondaryButton smallButton"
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

        <section className="card cardDense">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">TICKET DETAIL</p>
              <h2>
                {selected ? `Ticket #${selected.id}` : "Ticket Detail"}
              </h2>
            </div>
            {selected && (
              <span
                className={`pill tableBadge ${statusClass(
                  selected.status
                )}`}
              >
                {selected.status}
              </span>
            )}
          </div>

          {!selected ? (
            <div className="emptyState">
              <strong>Pilih ticket dari inbox.</strong>
              <span>Detail pesan dan aksi akan muncul di sini.</span>
            </div>
          ) : (
            <>
              <div className="moduleList">
                <div className="moduleRow">
                  <div>
                    <strong>User</strong>
                    <span>{selected.first_name ?? "-"}</span>
                    <span>
                      Username:{" "}
                      {selected.username
                        ? `@${selected.username.replace(/^@/, "")}`
                        : "-"}
                    </span>
                    <span>User ID: {selected.user_id}</span>
                  </div>
                </div>

                <div className="moduleRow">
                  <div>
                    <strong>Topic</strong>
                    <span>{selected.topic}</span>
                  </div>
                </div>

                <div className="moduleRow">
                  <div>
                    <strong>Message</strong>
                    <span style={{ whiteSpace: "pre-wrap" }}>
                      {selected.message}
                    </span>
                  </div>
                </div>

                <div className="moduleRow">
                  <div>
                    <strong>Status</strong>
                    <span>{selected.status}</span>
                    <span>Created: {dateTime(selected.created_at)}</span>
                    <span>Replied: {dateTime(selected.replied_at)}</span>
                    <span>
                      Legacy owner message refs:{" "}
                      {selected.legacy_owner_message_count}
                    </span>
                  </div>
                </div>
              </div>

              {actionError && (
                <div className="errorBox" role="alert">
                  {actionError}
                </div>
              )}

              {lastAction && (
                <div className="noteBox success">
                  <strong>
                    {lastAction.replayed
                      ? "Replay (sudah ada)"
                      : "Aksi diantrikan (queued)"}
                  </strong>
                  {lastAction.action
                    ? ` Telegram action #${lastAction.action.id} / ${lastAction.action.status}.`
                    : " Tanpa outbox (reopen lokal)."}
                </div>
              )}

              {user.role === "OWNER" && (
                <>
                  <form
                    className="adminForm adminFormDense"
                    onSubmit={submitReply}
                  >
                    <label htmlFor="support-reply">Balas Ticket (OWNER)</label>
                    <textarea
                      id="support-reply"
                      value={replyMessage}
                      onChange={(e) =>
                        setReplyMessage(e.target.value)
                      }
                      placeholder="Tulis balasan owner..."
                      rows={4}
                      maxLength={3900}
                    />
                    <label htmlFor="support-owner-password">
                      Password OWNER saat ini
                    </label>
                    <input
                      id="support-owner-password"
                      type="password"
                      value={ownerPassword}
                      onChange={(e) =>
                        setOwnerPassword(e.target.value)
                      }
                      autoComplete="current-password"
                    />
                    <button
                      type="submit"
                      disabled={
                        actionBusy !== null ||
                        !replyMessage.trim() ||
                        ownerPassword.length === 0
                      }
                    >
                      {actionBusy === "reply"
                        ? "Mengantrikan..."
                        : "Kirim Balasan"}
                    </button>
                    <p className="fieldHint">
                      Balasan diantrikan sebagai planned Telegram action. Bukan
                      bukti delivered.
                    </p>
                  </form>

                  {selected.status !== "closed" ? (
                    <form
                      className="adminForm adminFormDense dangerZone"
                      onSubmit={(e) => {
                        e.preventDefault();
                        void submitClose();
                      }}
                    >
                      <label htmlFor="support-close">
                        Ketik CLOSE untuk konfirmasi
                      </label>
                      <input
                        id="support-close"
                        className="confirmInput"
                        value={closeConfirm}
                        onChange={(e) =>
                          setCloseConfirm(e.target.value)
                        }
                        placeholder="CLOSE"
                        autoComplete="off"
                      />
                      <label htmlFor="support-close-owner-password">
                        Password OWNER saat ini
                      </label>
                      <input
                        id="support-close-owner-password"
                        type="password"
                        value={ownerPassword}
                        onChange={(e) =>
                          setOwnerPassword(e.target.value)
                        }
                        autoComplete="current-password"
                      />
                      <button
                        type="submit"
                        className="dangerButton"
                        disabled={
                          actionBusy !== null ||
                          closeConfirm !== "CLOSE" ||
                          ownerPassword.length === 0
                        }
                      >
                        {actionBusy === "close"
                          ? "Memproses..."
                          : "Close Ticket"}
                      </button>
                    </form>
                  ) : (
                    <form
                      className="adminForm adminFormDense"
                      onSubmit={(e) => {
                        e.preventDefault();
                        void submitReopen();
                      }}
                    >
                      <label htmlFor="support-reopen">
                        Ketik REOPEN untuk konfirmasi
                      </label>
                      <input
                        id="support-reopen"
                        className="confirmInput"
                        value={reopenConfirm}
                        onChange={(e) =>
                          setReopenConfirm(e.target.value)
                        }
                        placeholder="REOPEN"
                        autoComplete="off"
                      />
                      <label htmlFor="support-reopen-owner-password">
                        Password OWNER saat ini
                      </label>
                      <input
                        id="support-reopen-owner-password"
                        type="password"
                        value={ownerPassword}
                        onChange={(e) =>
                          setOwnerPassword(e.target.value)
                        }
                        autoComplete="current-password"
                      />
                      <button
                        type="submit"
                        className="secondaryButton"
                        disabled={
                          actionBusy !== null ||
                          reopenConfirm !== "REOPEN" ||
                          ownerPassword.length === 0
                        }
                      >
                        {actionBusy === "reopen"
                          ? "Memproses..."
                          : "Reopen Ticket"}
                      </button>
                    </form>
                  )}
                </>
              )}

              <div className="botActions">
                <Link
                  className="secondaryButton smallButton"
                  href={`/admin/payment/users/${selected.user_id}`}
                >
                  Buka User Detail
                </Link>
              </div>
            </>
          )}
        </section>
      </section>
    </AppShell>
  );
}
