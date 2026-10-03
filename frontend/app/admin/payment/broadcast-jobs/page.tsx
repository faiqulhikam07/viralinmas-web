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
  BroadcastTemplate,
  getBroadcastTemplates,
} from "@/lib/broadcast-templates";

import {
  BroadcastChatTarget,
  BroadcastJob,
  BroadcastPlanAudience,
  broadcastAudienceLabel,
  cancelBroadcastJob,
  dispatchBroadcastJob,
  getBroadcastChatTargets,
  getBroadcastJobs,
  planBroadcastJob,
} from "@/lib/broadcast-jobs";


// PAY-022: NEW broadcast hanya menawarkan dua audience ini.
// `pending` dan `package` tidak lagi tersedia untuk job baru,
// tetapi tetap dapat ditampilkan pada job historis.
const PLAN_AUDIENCE_OPTIONS: {
  value: BroadcastPlanAudience;
  label: string;
}[] = [
  {
    value: "all_users",
    label: "Semua User Bot",
  },
  {
    value: "active_members",
    label: "Semua User / Member VIP",
  },
  {
    value: "channel_group",
    label: "Channel / Grup",
  },
];

const CHAT_PAGE_SIZE = 5;

const PAGE_SUBTITLE =
  "Planning control plane / OWNER only";


// Status pill tone. `planned` dan `processing` adalah kondisi yang sedang
// berjalan, `failed`/`cancelled` adalah masalah — keduanya harus lebih
// menonjol daripada job selesai.
function statusTone(
  status: BroadcastJob["status"]
) {
  if (
    status === "completed"
  ) {
    return "active";
  }

  if (
    status === "failed"
    || status === "cancelled"
  ) {
    return "red";
  }

  return "amber";
}


// Job yang sudah selesai tetap bisa dibaca, tetapi barisnya meredup
// supaya antrean aktif lebih mudah dipindai.
function isQuietJob(
  job: BroadcastJob
) {
  return (
    job.status === "completed"
  );
}


function isPlanAudience(
  value: string
): value is BroadcastPlanAudience {
  return PLAN_AUDIENCE_OPTIONS.some(
    (option) =>
      option.value === value
  );
}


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


function jobAudienceLabel(
  job: BroadcastJob
) {
  const base = broadcastAudienceLabel(
    job.audience
  );

  if (
    job.audience === "package"
    && job.audience_package_id !== null
  ) {
    return (
      `${base} #${job.audience_package_id}`
    );
  }

  return base;
}


export default function BroadcastJobsPage() {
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
    jobs,
    setJobs,
  ] =
    useState<BroadcastJob[]>(
      []
    );

  const [
    templates,
    setTemplates,
  ] =
    useState<BroadcastTemplate[]>(
      []
    );

  const [
    templateId,
    setTemplateId,
  ] =
    useState("");

  const [
    audience,
    setAudience,
  ] =
    useState<BroadcastPlanAudience>(
      "all_users"
    );

  const [
    reason,
    setReason,
  ] =
    useState("");

  const [
    chatTargets,
    setChatTargets,
  ] = useState<BroadcastChatTarget[]>([]);

  const [
    selectedChatIds,
    setSelectedChatIds,
  ] = useState<number[]>([]);

  const [
    chatPage,
    setChatPage,
  ] = useState(0);

  const [
    loadingTargets,
    setLoadingTargets,
  ] = useState(false);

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


  async function reloadJobs() {
    const response =
      await getBroadcastJobs();

    setJobs(
      response.data
    );
  }


  async function reloadChatTargets() {
    setLoadingTargets(true);
    setError("");
    try {
      const response = await getBroadcastChatTargets();
      setChatTargets(response.data);
      setSelectedChatIds((current) => current.filter((chatId) =>
        response.data.some((item) => item.chat_id === chatId && item.eligible)
      ));
      setChatPage(0);
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal memverifikasi channel/grup."
      );
    } finally {
      setLoadingTargets(false);
    }
  }


  useEffect(() => {
    let cancelled = false;

    async function bootstrap() {
      try {
        const me = await getMe();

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

        setUser(me.data);

        const [
          jobsResponse,
          templatesResponse,
        ] = await Promise.all([
          getBroadcastJobs(),
          getBroadcastTemplates(),
        ]);

        if (cancelled) {
          return;
        }

        setJobs(
          jobsResponse.data
        );

        setTemplates(
          templatesResponse.data
        );

        if (
          templatesResponse.data.length
          > 0
        ) {
          setTemplateId(
            String(
              templatesResponse.data[0].id
            )
          );
        }

      } catch (e) {
        if (cancelled) {
          return;
        }

        setError(
          e instanceof Error
            ? e.message
            : "Gagal memuat Broadcast Jobs."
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


  function changeAudience(
    value: string
  ) {
    const next = isPlanAudience(value) ? value : "all_users";
    setAudience(next);
    if (next === "channel_group") {
      void reloadChatTargets();
    }
  }


  function toggleChatTarget(chatId: number) {
    setSelectedChatIds((current) =>
      current.includes(chatId)
        ? current.filter((value) => value !== chatId)
        : [...current, chatId].sort((a, b) => a - b)
    );
  }


  async function submit(
    e: FormEvent
  ) {
    e.preventDefault();

    setError("");
    setSuccess("");

    const parsedTemplateId =
      Number(templateId);

    if (
      !Number.isInteger(
        parsedTemplateId
      )
      || parsedTemplateId <= 0
    ) {
      setError(
        "Pilih template."
      );

      return;
    }

    if (
      reason.trim().length < 3
    ) {
      setError(
        "Alasan minimal 3 karakter."
      );

      return;
    }

    if (audience === "channel_group" && selectedChatIds.length === 0) {
      setError("Pilih minimal satu channel/grup eligible.");
      return;
    }

    setSaving(true);

    try {
      const response =
        await planBroadcastJob({
          template_id:
            parsedTemplateId,
          audience,
          reason:
            reason.trim(),
          idempotency_key:
            crypto.randomUUID(),
          chat_ids:
            audience === "channel_group"
              ? selectedChatIds
              : [],
        });

      setSuccess(
        `Job #${response.data.id} `
        + `direncanakan untuk `
        + `${response.data.target_count} `
        + `recipient.`
      );

      setReason("");
      setSelectedChatIds([]);

      await reloadJobs();

    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal membuat broadcast job."
      );

    } finally {
      setSaving(false);
    }
  }

  const eligibleChatTargets = chatTargets.filter((item) => item.eligible);
  const maxChatPage = Math.max(
    0,
    Math.ceil(chatTargets.length / CHAT_PAGE_SIZE) - 1
  );
  const visibleChatTargets = chatTargets.slice(
    chatPage * CHAT_PAGE_SIZE,
    (chatPage + 1) * CHAT_PAGE_SIZE
  );
  const selectedChatTargets = chatTargets.filter(
    (item) => item.chat_id !== null && selectedChatIds.includes(item.chat_id)
  );
  const selectedTemplate = templates.find(
    (template) => String(template.id) === templateId
  );


  async function cancelJob(
    job: BroadcastJob
  ) {
    const cancelReason =
      window.prompt(
        "Alasan pembatalan job:"
      );

    if (
      cancelReason === null
    ) {
      return;
    }

    if (
      cancelReason.trim().length < 3
    ) {
      setError(
        "Alasan pembatalan minimal "
        + "3 karakter."
      );

      return;
    }

    const ownerPassword =
      window.prompt(
        "Password OWNER (wajib untuk membatalkan job):"
      );

    if (
      ownerPassword === null
    ) {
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

    setError("");
    setSuccess("");

    try {
      await cancelBroadcastJob(
        job.id,
        cancelReason.trim(),
        ownerPassword
      );

      setSuccess(
        `Job #${job.id} dibatalkan.`
      );

      await reloadJobs();

    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal membatalkan job."
      );
    }
  }


  async function dispatchJob(
    job: BroadcastJob
  ) {
    const confirmText =
      window.prompt(
        `Kirim Job #${job.id} (${job.template_name}) ke worker queue?\nKetik "SEND" untuk konfirmasi:`
      );

    if (
      confirmText === null
    ) {
      return;
    }

    if (
      confirmText.trim().toUpperCase()
      !== "SEND"
    ) {
      setError(
        'Konfirmasi pengiriman harus "SEND".'
      );

      return;
    }

    const dispatchReason =
      window.prompt(
        "Alasan dispatch (minimal 3 karakter):",
        job.reason || "Dispatch to worker"
      );

    if (
      dispatchReason === null
    ) {
      return;
    }

    if (
      dispatchReason.trim().length < 3
    ) {
      setError(
        "Alasan dispatch minimal 3 karakter."
      );

      return;
    }

    const ownerPassword =
      window.prompt(
        "Password OWNER (wajib untuk dispatch):"
      );

    if (
      ownerPassword === null
    ) {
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

    setError("");
    setSuccess("");

    try {
      await dispatchBroadcastJob(
        job.id,
        dispatchReason.trim(),
        ownerPassword
      );

      setSuccess(
        `Job #${job.id} berhasil di-dispatch ke worker queue.`
      );

      await reloadJobs();

    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal dispatch broadcast job."
      );
    }
  }


  if (
    loading
    || !user
  ) {
    return (
      <AppShell
        user={user}
        title="Broadcast Jobs"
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
        <AdminContentLoading label="Broadcast Jobs" rows={4} />
      </AppShell>
    );
  }


  const plannedCount =
    jobs.filter(
      (job) => job.status === "planned"
    ).length;

  const runningCount =
    jobs.filter(
      (job) => job.status === "processing"
    ).length;

  const problemCount =
    jobs.filter(
      (job) =>
        job.status === "failed"
        || job.status === "cancelled"
    ).length;

  const completedCount =
    jobs.filter(
      (job) => job.status === "completed"
    ).length;


  return (
    <AppShell
      user={user}
      title="Broadcast Jobs"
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
            PAYMENT / BROADCAST JOBS
          </p>

          <h1>
            Broadcast Jobs
          </h1>

          <p className="muted">
            Planning control plane. Plan menyimpan snapshot
            template dan snapshot recipient; dispatch ke worker
            tetap memerlukan aksi OWNER eksplisit.
          </p>
        </div>
      </section>


      <section className="inlineStats">
        <div className="inlineStat">
          <span>
            Total Job
          </span>

          <strong>
            {jobs.length}
          </strong>
        </div>

        <div className="inlineStat isWarning">
          <span>
            Planned
          </span>

          <strong>
            {plannedCount}
          </strong>
        </div>

        <div
          className={`inlineStat ${
            runningCount > 0
              ? "isInfo"
              : undefined
          }`}
        >
          <span>
            Processing
          </span>

          <strong>
            {runningCount}
          </strong>
        </div>

        <div
          className={`inlineStat ${
            problemCount > 0
              ? "isDanger"
              : undefined
          }`}
        >
          <span>
            Failed / Cancelled
          </span>

          <strong>
            {problemCount}
          </strong>
        </div>

        <div className="inlineStat isSuccess">
          <span>
            Completed
          </span>

          <strong>
            {completedCount}
          </strong>
        </div>
      </section>


      <div className="noteBox warning">
        <strong>
          Plan tidak mengirim apa pun
        </strong>

        <p>
          Membuat job hanya menyimpan snapshot di PostgreSQL DEV
          dengan status PLANNED. Pengiriman ke execution worker
          memerlukan aksi dispatch eksplisit dengan konfirmasi
          &quot;SEND&quot;.
        </p>
      </div>


      <section className="opsLayout">
        <section className="card cardTable">
          <div className="tableToolbar">
            <div className="panelHeading">
              <div>
                <p className="eyebrow">
                  JOB QUEUE
                </p>

                <h2>
                  Daftar Job
                </h2>
              </div>
            </div>

            <div className="tableToolbarRight">
              <span className="panelMeta">
                {jobs.length} job
              </span>
            </div>
          </div>

          <div className="dataTableWrap">
            <table className="dataTable">
              <thead>
                <tr>
                  <th>
                    Job
                  </th>

                  <th>
                    Status
                  </th>

                  <th>
                    Audience
                  </th>

                  <th data-align="right">
                    Progres
                  </th>

                  <th>
                    Timeline
                  </th>

                  <th>
                    Aksi
                  </th>
                </tr>
              </thead>

              <tbody>
                {jobs.length === 0 && (
                  <tr>
                    <td colSpan={6}>
                      <div className="emptyState">
                        <strong>
                          Belum ada broadcast job.
                        </strong>

                        <span>
                          Gunakan panel Plan Broadcast di
                          samping untuk membuat job
                          pertama.
                        </span>
                      </div>
                    </td>
                  </tr>
                )}

                {jobs.map(
                  (job) => {
                    const canDispatch =
                      job.status === "planned"
                      && !job.execution_requested_at
                      && job.audience !== "pending"
                      && job.audience !== "package";

                    const canCancel =
                      job.status === "planned";

                    const delivered =
                      job.sent_count
                      + job.failed_count
                      + job.skipped_count;

                    const meterWidth =
                      job.target_count > 0
                        ? (delivered / job.target_count) * 100
                        : 0;

                    return (
                      <tr
                        className={
                          isQuietJob(job)
                            ? "isQuiet"
                            : undefined
                        }
                        key={job.id}
                      >
                        <td>
                          <strong>
                            Job #{job.id}
                          </strong>

                          <small className="cellClamp" title={job.template_name}>
                            {job.template_name}
                          </small>
                        </td>

                        <td>
                          <div
                            className="valueStack isStart"
                          >
                            <span
                              className={`pill tableBadge ${
                                statusTone(
                                  job.status
                                )
                              }`}
                            >
                              {job.status}
                            </span>

                            {job.execution_requested_at && (
                              <span
                                className="pill tableBadge info"
                              >
                                dispatched
                              </span>
                            )}
                          </div>
                        </td>

                        <td>
                          <span className="breakable">
                            {jobAudienceLabel(job)}
                          </span>
                        </td>

                        <td data-align="right">
                          <div
                            className="valueStack"
                          >
                            <span>
                              {delivered} /{" "}
                              {job.target_count}
                            </span>

                            {job.target_count > 0 && (
                              <span
                                className="meter"
                              >
                                <span
                                  className="meterSeg sent"
                                  style={{
                                    width: `${
                                      (job.sent_count /
                                        job.target_count) *
                                      100
                                    }%`,
                                  }}
                                />
                                <span
                                  className="meterSeg failed"
                                  style={{
                                    width: `${
                                      (job.failed_count /
                                        job.target_count) *
                                      100
                                    }%`,
                                  }}
                                />
                                <span
                                  className="meterSeg skipped"
                                  style={{
                                    width: `${
                                      (job.skipped_count /
                                        job.target_count) *
                                      100
                                    }%`,
                                  }}
                                />
                                <span
                                  style={{
                                    width: `${
                                      100 - meterWidth
                                    }%`,
                                  }}
                                />
                              </span>
                            )}
                          </div>
                        </td>

                        <td>
                          <span className="valueStack isStart">
                            <small>
                              {dateTime(
                                job.created_at
                              )}
                            </small>

                            {job.execution_requested_at && (
                              <small>
                                dispatch{" "}
                                {dateTime(
                                  job.execution_requested_at
                                )}
                              </small>
                            )}

                            {job.completed_at && (
                              <small>
                                selesai{" "}
                                {dateTime(
                                  job.completed_at
                                )}
                              </small>
                            )}

                            {job.cancelled_at && (
                              <small>
                                batal{" "}
                                {dateTime(
                                  job.cancelled_at
                                )}
                              </small>
                            )}
                          </span>
                        </td>

                        <td>
                          <div className="botActions">
                            {canDispatch && (
                              <button
                                className="smallButton"
                                onClick={() =>
                                  dispatchJob(job)
                                }
                                type="button"
                              >
                                Dispatch
                              </button>
                            )}

                            {canCancel && (
                              <button
                                className="secondaryButton smallButton"
                                onClick={() =>
                                  cancelJob(job)
                                }
                                type="button"
                              >
                                Cancel
                              </button>
                            )}

                            {!canDispatch
                              && !canCancel && (
                              <span className="muted">
                                -
                              </span>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  }
                )}
              </tbody>
            </table>
          </div>

          <div className="tableFooter">
            <span className="paginationInfo">
              {plannedCount} planned ·{" "}
              {runningCount} processing ·{" "}
              {completedCount} completed ·{" "}
              {problemCount} bermasalah
            </span>

            <span className="paginationInfo">
              Bar progres: hijau sent · merah failed · kuning skipped
            </span>
          </div>
        </section>


        <section className="card cardDense">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">
                NEW PLAN
              </p>

              <h2>
                Plan Broadcast Job
              </h2>
            </div>
          </div>

          <form
            className="adminForm adminFormDense"
            onSubmit={submit}
          >
            <label>
              Template
            </label>

            <Select
              value={templateId}
              onChange={setTemplateId}
              options={templates.map((template) => ({
                value: String(template.id),
                label: `#${template.id} - ${template.name}`,
              }))}
            />

            <label>
              Target Audience
            </label>

            <Select
              value={audience}
              onChange={(v) => changeAudience(v)}
              options={PLAN_AUDIENCE_OPTIONS}
            />

            <p className="fieldHint">
              Untuk NEW broadcast WEB, audience dibatasi ke
              Semua User Bot dan Semua User / Member VIP,
              atau Channel / Grup yang lulus verifikasi
              strict-green. Audience Pending dan Package tidak
              lagi ditawarkan; job historis dengan audience
              tersebut tetap dapat dibaca. User yang sedang
              berada di Bot Blocklist otomatis tidak
              dimasukkan.
            </p>

            {audience === "channel_group" && (
              <section className="adminForm adminFormDense">
                <div className="panelHeading">
                  <div>
                    <strong>
                      Pilih Channel / Grup
                    </strong>

                    <p className="fieldHint">
                      Backend memverifikasi ulang
                      akses bot. Hanya target hijau
                      yang dapat dipilih.
                    </p>
                  </div>

                  <button
                    type="button"
                    className="secondaryButton smallButton"
                    disabled={loadingTargets}
                    onClick={() => void reloadChatTargets()}
                  >
                    {loadingTargets
                      ? "Memeriksa..."
                      : "Periksa ulang"}
                  </button>
                </div>

                <div className="formActions">
                  <button
                    type="button"
                    className="secondaryButton smallButton"
                    disabled={eligibleChatTargets.length === 0}
                    onClick={() => setSelectedChatIds(
                      eligibleChatTargets
                        .map((item) => item.chat_id)
                        .filter((chatId): chatId is number => chatId !== null)
                        .sort((a, b) => a - b)
                    )}
                  >
                    Pilih semua eligible
                  </button>

                  <button
                    type="button"
                    className="secondaryButton smallButton"
                    disabled={selectedChatIds.length === 0}
                    onClick={() => setSelectedChatIds([])}
                  >
                    Bersihkan
                  </button>

                  <span className="panelMeta">
                    {selectedChatIds.length} dipilih
                  </span>
                </div>

                <div className="checkList">
                  {loadingTargets
                    && visibleChatTargets.length === 0 && (
                    <div className="checkRow">
                      <span className="muted">
                        Memverifikasi channel/grup...
                      </span>
                    </div>
                  )}

                  {!loadingTargets && visibleChatTargets.length === 0 && (
                    <div className="checkRow">
                      <span className="muted">
                        Tidak ada target registry yang dapat ditampilkan.
                      </span>
                    </div>
                  )}

                  {visibleChatTargets.map((target, index) => {
                    const chatId = target.chat_id;
                    const checked = chatId !== null && selectedChatIds.includes(chatId);
                    return (
                      <label
                        className="checkRow"
                        key={`${chatId ?? "invalid"}-${index}`}
                        style={{ cursor: target.eligible ? "pointer" : "not-allowed" }}
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          disabled={!target.eligible || chatId === null}
                          onChange={() => chatId !== null && toggleChatTarget(chatId)}
                        />
                        <span>
                          <strong>
                            {target.title}
                          </strong>

                          <small className="mono">
                            {target.chat_type} /{" "}
                            {chatId ?? "chat_id belum valid"}
                          </small>

                          <small>
                            {target.eligible
                              ? `Admin + invite + promote${target.chat_type === "channel" ? " + post" : ""}`
                              : `${target.reason_code}: ${target.reason}`}
                          </small>
                        </span>
                      </label>
                    );
                  })}
                </div>

                {chatTargets.length > CHAT_PAGE_SIZE && (
                  <div className="formActions">
                    <button type="button" className="secondaryButton smallButton"
                      disabled={chatPage === 0}
                      onClick={() => setChatPage((page) => Math.max(0, page - 1))}>
                      Sebelumnya
                    </button>
                    <span className="panelMeta">
                      Halaman {chatPage + 1} /{" "}
                      {maxChatPage + 1}
                    </span>
                    <button type="button" className="secondaryButton smallButton"
                      disabled={chatPage >= maxChatPage}
                      onClick={() => setChatPage((page) => Math.min(maxChatPage, page + 1))}>
                      Berikutnya
                    </button>
                  </div>
                )}

                <div className="noteBox">
                  <strong>
                    Review sebelum PLAN
                  </strong>

                  <p>
                    Template:{" "}
                    {selectedTemplate?.name ?? "Belum dipilih"}
                    {" · "}Media:{" "}
                    {selectedTemplate?.media_type ?? "-"}
                  </p>

                  <p>
                    Pesan:{" "}
                    {selectedTemplate?.caption
                      ? selectedTemplate.caption.slice(0, 120)
                      : "(kosong)"}
                  </p>

                  <p>
                    Button:{" "}
                    {selectedTemplate?.button_text
                      ? `${selectedTemplate.button_text} — ${selectedTemplate.button_url ?? "URL kosong"}`
                      : "Tidak ada"}
                    {" · "}Audience: Channel / Grup
                    {" · "}Target:{" "}
                    {selectedChatTargets.length}
                  </p>

                  {selectedChatTargets.length === 0 ? (
                    <p>
                      Belum ada channel/grup dipilih.
                    </p>
                  ) : (
                    <ul>
                      {selectedChatTargets.map((target) => (
                        <li key={target.chat_id}>
                          {target.title} ({target.chat_id}) — strict-green
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </section>
            )}

            <label>
              Alasan / Campaign Note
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
                "Contoh: reminder VIP. "
                + "Jangan isi token/secret."
              }
            />

            <div className="formActions">
              <button
                disabled={
                  saving
                  || templates.length === 0
                }
                type="submit"
              >
                {saving
                  ? "Planning..."
                  : "Plan Broadcast Job"}
              </button>
            </div>
          </form>
        </section>
      </section>
    </AppShell>
  );
}
