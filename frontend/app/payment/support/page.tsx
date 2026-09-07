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
  AuthUser,
  getMe,
} from "@/lib/api";

import {
  PaymentSupportTicket,
  SupportTicketStatus,
  getSupportTicket,
  getSupportTickets,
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
            "/payment"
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


  if (
    loading
    || !user
  ) {
    return (
      <main className="loadingPage">
        {error
          ? error
          : "Memuat Support Inbox..."}
      </main>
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
          READ-ONLY INBOX
        </p>

        <h2>
          Payment Support Inbox
        </h2>

        <p className="muted">
          Menampilkan histori support
          yang sudah dimigrasikan ke
          PostgreSQL DEV.
        </p>

        <p className="muted">
          Belum ada Telegram Reply,
          perubahan status, atau
          perubahan VPS production.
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

          <select
            value={statusFilter}
            onChange={(e) =>
              setStatusFilter(
                e.target.value === "open"
                  ? "open"
                  : e.target.value
                    === "replied"
                    ? "replied"
                    : e.target.value
                      === "closed"
                      ? "closed"
                      : ""
              )
            }
          >
            <option value="">
              Semua Status
            </option>

            <option value="open">
              Open
            </option>

            <option value="replied">
              Replied
            </option>

            <option value="closed">
              Closed
            </option>
          </select>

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

              <Link
                className="secondaryButton"
                href={
                  `/payment/users/${selected.user_id}`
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
