"use client";

import { use, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import { AuthUser, getMe } from "@/lib/api";
import { BotProvisioningJob, getProvisioningJob } from "@/lib/bot-provisioning";

export default function ProvisioningJobDetailPage({
  params,
}: {
  params: Promise<{ reference: string }>;
}) {
  const { reference } = use(params);
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [job, setJob] = useState<BotProvisioningJob | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    async function bootstrap() {
      try {
        const me = await getMe();
        if (cancelled) return;
        setUser(me.data);
        try {
          const response = await getProvisioningJob(decodeURIComponent(reference));
          if (!cancelled) setJob(response.data);
        } catch (e) {
          if (!cancelled) setError(e instanceof Error ? e.message : "Gagal memuat job.");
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
  }, [router, reference]);

  if (loading || !user) {
    return <main className="loadingPage">Memuat provisioning job...</main>;
  }

  return (
    <AppShell
      user={user}
      title="Provisioning Job Detail"
      subtitle={decodeURIComponent(reference)}
    >
      {error && (
        <div className="errorBox" role="alert">
          {error}
        </div>
      )}
      <div className="infoBox">
        <strong>Control-plane request only — runtime provisioning is not executed by this screen.</strong>
      </div>
      {job && (
        <section className="card dashboardSection">
          <p className="eyebrow">JOB {job.job_reference}</p>
          <h2>{job.state}</h2>
          <div className="moduleList">
            <div className="moduleRow"><span>Entitlement: {job.entitlement_reference}</span></div>
            <div className="moduleRow"><span>Customer/product/plan: {job.customer_id} / {job.product_id} / {job.plan_id}</span></div>
            <div className="moduleRow"><span>Definition/release: {job.definition_key} @ {job.selected_release_version} ({job.selected_release_id})</span></div>
            <div className="moduleRow"><span>BotInstance: {job.bot_instance_id ?? "belum dibuat (future executor)"}</span></div>
            <div className="moduleRow"><span>Attempt: {job.attempt_count} · Error: {job.last_error_code ?? "-"}</span></div>
          </div>
        </section>
      )}
    </AppShell>
  );
}
