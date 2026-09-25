"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import { AuthUser, getMe } from "@/lib/api";
import {
  BotProvisioningJob,
  cancelProvisioningJob,
  enqueueProvisioningJob,
  listProvisioningJobs,
} from "@/lib/bot-provisioning";

export default function ProvisioningJobsPage() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [jobs, setJobs] = useState<BotProvisioningJob[]>([]);
  const [entitlementReference, setEntitlementReference] = useState("");
  const [releaseId, setReleaseId] = useState("");
  const [stateFilter, setStateFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const isOwner = user?.role === "OWNER";

  const loadAll = useCallback(async () => {
    const response = await listProvisioningJobs(stateFilter || undefined);
    setJobs(response.data);
  }, [stateFilter]);

  useEffect(() => {
    let cancelled = false;
    async function bootstrap() {
      try {
        const me = await getMe();
        if (cancelled) return;
        setUser(me.data);
        try {
          await loadAll();
        } catch (e) {
          if (!cancelled) setError(e instanceof Error ? e.message : "Gagal memuat data.");
        }
      } catch {
        router.replace("/login");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    bootstrap();
    return () => {
      cancelled = true;
    };
  }, [router, loadAll]);

  async function submitEnqueue(e: FormEvent) {
    e.preventDefault();
    if (!entitlementReference.trim()) {
      setError("Isi entitlement reference.");
      return;
    }
    setError("");
    setSuccess("");
    setSaving(true);
    try {
      const job = await enqueueProvisioningJob({
        entitlement_reference: entitlementReference.trim().toUpperCase(),
        release_id: releaseId ? Number(releaseId) : null,
      });
      setEntitlementReference("");
      setReleaseId("");
      await loadAll();
      setSuccess(job.data.reused ? "Job aktif sudah ada; dipakai ulang." : "Provisioning job dibuat (PENDING).");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Gagal membuat provisioning job.");
    } finally {
      setSaving(false);
    }
  }

  async function submitCancel(jobReference: string) {
    setError("");
    setSuccess("");
    try {
      await cancelProvisioningJob(jobReference);
      await loadAll();
      setSuccess("Job PENDING dibatalkan.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Gagal membatalkan job.");
    }
  }

  function formatDate(value: string | null): string {
    if (!value) return "-";
    return new Date(value).toLocaleString("id-ID");
  }

  if (loading || !user) {
    return <main className="loadingPage">Memuat provisioning jobs...</main>;
  }

  return (
    <AppShell
      user={user}
      title="Provisioning Jobs"
      subtitle="Control-plane request rental provisioning"
    >
      {error && (
        <div className="errorBox" role="alert">
          {error}
        </div>
      )}
      {success && <div className="successBox">{success}</div>}

      <div className="infoBox">
        <strong>Control-plane request only — runtime provisioning is not executed by this screen.</strong>
      </div>

      <section className="card dashboardSection">
        <p className="eyebrow">PROVISIONING JOBS</p>
        <h2>Daftar Job ({jobs.length})</h2>
        <label>
          Filter state
          <select value={stateFilter} onChange={(e) => setStateFilter(e.target.value)}>
            <option value="">Semua</option>
            <option value="PENDING">PENDING</option>
            <option value="RUNNING">RUNNING</option>
            <option value="SUCCEEDED">SUCCEEDED</option>
            <option value="FAILED">FAILED</option>
            <option value="CANCELLED">CANCELLED</option>
          </select>
        </label>
        <div className="moduleList">
          {jobs.length === 0 && (
            <div className="moduleRow">
              <span className="muted">Belum ada provisioning job.</span>
            </div>
          )}
          {jobs.map((job) => (
            <div className="moduleRow" key={job.job_reference}>
              <div>
                <strong>
                  {job.job_reference} · {job.definition_key} @ {job.selected_release_version}
                </strong>
                <span>
                  Entitlement {job.entitlement_reference} · State {job.state}
                </span>
                <span className="muted">
                  Dibuat: {formatDate(job.created_at)} · Diupdate: {formatDate(job.updated_at)}
                  {job.last_error_code ? ` · ${job.last_error_code}` : ""}
                  {job.bot_instance_id ? ` · instance ${job.bot_instance_id}` : " · belum ada BotInstance"}
                </span>
              </div>
              <div className="botActions">
                <Link
                  href={`/admin/provisioning/${encodeURIComponent(job.job_reference)}`}
                  className="secondaryButton smallButton"
                >
                  Detail
                </Link>
                {isOwner && job.state === "PENDING" && (
                  <button
                    type="button"
                    className="secondaryButton smallButton"
                    onClick={() => submitCancel(job.job_reference)}
                  >
                    Batalkan
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </section>

      {isOwner && (
        <section className="card dashboardSection">
          <p className="eyebrow">ENQUEUE PROVISIONING</p>
          <h2>Request Baru</h2>
          <form className="adminForm" onSubmit={submitEnqueue}>
            <label>
              Entitlement reference <span className="required">*</span>
              <input
                value={entitlementReference}
                onChange={(e) => setEntitlementReference(e.target.value)}
                placeholder="RNT-XXXXXXXXXXXXXXXXXXXX"
                maxLength={32}
                required
                disabled={saving}
              />
            </label>
            <label>
              Release ID (opsional; default current aktif)
              <input
                value={releaseId}
                onChange={(e) => setReleaseId(e.target.value)}
                placeholder="kosongkan untuk current release"
                inputMode="numeric"
                disabled={saving}
              />
            </label>
            <button type="submit" disabled={saving}>
              {saving ? "Menyimpan..." : "Enqueue PENDING"}
            </button>
          </form>
        </section>
      )}
    </AppShell>
  );
}
