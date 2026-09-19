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
  BroadcastJob,
  BroadcastPlanAudience,
  broadcastAudienceLabel,
  cancelBroadcastJob,
  dispatchBroadcastJob,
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
];


function isPlanAudience(
  value: string
): value is BroadcastPlanAudience {
  return PLAN_AUDIENCE_OPTIONS.some(
    (option) =>
      option.value === value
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


  useEffect(() => {
    let cancelled = false;

    async function bootstrap() {
      try {
        const me = await getMe();

        if (cancelled) {
          return;
        }

        if (
          me.data.role !== "OWNER"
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
    setAudience(
      isPlanAudience(value)
        ? value
        : "all_users"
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
        });

      setSuccess(
        `Job #${response.data.id} `
        + `direncanakan untuk `
        + `${response.data.target_count} `
        + `recipient.`
      );

      setReason("");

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

    setError("");
    setSuccess("");

    try {
      await cancelBroadcastJob(
        job.id,
        cancelReason.trim()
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

    setError("");
    setSuccess("");

    try {
      await dispatchBroadcastJob(
        job.id,
        dispatchReason.trim()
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
      <main className="loadingPage">
        {error
          ? error
          : "Memuat Broadcast Jobs..."}
      </main>
    );
  }


  return (
    <AppShell
      user={user}
      title="Broadcast Jobs"
      subtitle={
        "Planning control plane "
        + "/ OWNER only"
      }
    >
      <section
        className="card dashboardSection"
      >
        <p className="eyebrow">
          SAFE DISPATCH CONTROL PLANE
        </p>

        <h2>
          Plan Broadcast
        </h2>

        <p className="muted">
          Membuat job menyimpan snapshot template dan snapshot
          recipient di PostgreSQL DEV (status: PLANNED).
        </p>

        <p className="muted">
          Pengiriman ke execution worker memerlukan aksi dispatch eksplisit
          dengan konfirmasi &quot;SEND&quot;.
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
            NEW PLAN
          </p>

          <h2>
            Buat Broadcast Job
          </h2>

          <form
            className="adminForm"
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

            <p className="muted">
              Untuk NEW broadcast WEB,
              audience dibatasi ke
              Semua User Bot dan
              Semua User / Member VIP.
              Audience Pending dan
              Package tidak lagi
              ditawarkan.
            </p>

            <p className="muted">
              Broadcast job historis
              dengan audience Pending
              atau Package tetap dapat
              dibaca dan di-dispatch.
            </p>
            <p className="muted">
              User yang sedang berada
              di Bot Blocklist otomatis
              tidak dimasukkan.
            </p>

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
              disabled={
                saving
                || templates.length === 0
              }
            >
              {saving
                ? "Planning..."
                : "Plan Broadcast Job"}
            </button>
          </form>
        </section>

        <section className="card">
          <p className="eyebrow">
            JOB QUEUE
          </p>

          <h2>
            Broadcast Jobs
          </h2>

          <div className="moduleList">
            {jobs.length === 0 && (
              <div className="moduleRow">
                <span className="muted">
                  Belum ada broadcast job.
                </span>
              </div>
            )}

            {jobs.map(
              (job) => (
                <div
                  className="moduleRow"
                  key={job.id}
                >
                  <div>
                    <strong>
                      Job #{job.id}
                      {" - "}
                      {job.template_name}
                    </strong>

                    <span>
                      {jobAudienceLabel(job)}
                      {" / "}
                      {job.status.toUpperCase()}
                      {job.execution_requested_at && (
                        <>
                          {" • "}
                          <span style={{ color: "#0284c7", fontWeight: 700 }}>
                            DISPATCHED
                          </span>
                        </>
                      )}
                    </span>

                    <span>
                      Target:{" "}
                      {job.target_count}
                    </span>

                    <span>
                      Sent:{" "}
                      {job.sent_count}
                      {" / Failed: "}
                      {job.failed_count}
                      {" / Skipped: "}
                      {job.skipped_count}
                    </span>
                  </div>

                  <div className="botActions">
                    {job.status === "planned" && !job.execution_requested_at && (
                      <button
                        className="smallButton"
                        onClick={() => dispatchJob(job)}
                      >
                        Dispatch (SEND)
                      </button>
                    )}

                    {job.status === "planned" && (
                      <button
                        className={
                          "secondaryButton "
                          + "smallButton"
                        }
                        onClick={() =>
                          cancelJob(job)
                        }
                      >
                        Cancel Plan
                      </button>
                    )}
                  </div>
                </div>
              )
            )}
          </div>
        </section>
      </section>
    </AppShell>
  );
}
