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
  BroadcastTemplate,
  getBroadcastTemplates,
} from "@/lib/broadcast-templates";

import {
  BroadcastAudience,
  BroadcastJob,
  cancelBroadcastJob,
  dispatchBroadcastJob,
  getBroadcastJobs,
  planBroadcastJob,
} from "@/lib/broadcast-jobs";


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
    useState<BroadcastAudience>(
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
            "/payment"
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

            <select
              value={templateId}
              onChange={(e) =>
                setTemplateId(
                  e.target.value
                )
              }
              required
            >
              {templates.map(
                (template) => (
                  <option
                    key={template.id}
                    value={template.id}
                  >
                    #{template.id}
                    {" - "}
                    {template.name}
                  </option>
                )
              )}
            </select>

            <label>
              Target Audience
            </label>

            <select
              value={audience}
              onChange={(e) =>
                setAudience(
                  e.target.value ===
                    "active_members"
                    ? "active_members"
                    : "all_users"
                )
              }
            >
              <option value="all_users">
                All Users
              </option>

              <option value="active_members">
                Active Members
              </option>
            </select>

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
                      {job.audience}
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
