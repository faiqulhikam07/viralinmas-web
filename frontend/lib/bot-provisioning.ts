const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://localhost:8000/api/v1";

type ApiResponse<T> = {
  success: boolean;
  data: T;
  meta: Record<string, unknown>;
};

export type BotProvisioningJobState =
  | "PENDING"
  | "RUNNING"
  | "SUCCEEDED"
  | "FAILED"
  | "CANCELLED";

export type BotProvisioningJob = {
  job_reference: string;
  rental_entitlement_id: number;
  entitlement_reference: string;
  customer_id: number;
  product_id: number;
  plan_id: number;
  offer_id: number;
  bot_definition_id: number;
  definition_key: string;
  selected_release_id: number;
  selected_release_version: string;
  bot_instance_id: number | null;
  state: BotProvisioningJobState;
  attempt_count: number;
  last_error_code: string | null;
  requested_by_admin_id: number;
  created_at: string;
  updated_at: string;
  reused: boolean;
};

export type BotProvisioningJobCancel = {
  job_reference: string;
  state: BotProvisioningJobState;
  changed: boolean;
};

async function provisioningRequest<T>(
  path: string,
  init: RequestInit = {},
): Promise<ApiResponse<T>> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    credentials: "include",
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      ...(init.headers ?? {}),
    },
  });

  if (!response.ok) {
    const error = (await response.json().catch(() => null)) as {
      detail?: string;
    } | null;
    throw new Error(error?.detail ?? `Request failed (${response.status})`);
  }

  return response.json();
}

export const listProvisioningJobs = (state?: string) =>
  provisioningRequest<BotProvisioningJob[]>(
    state
      ? `/bot-provisioning-jobs?state=${encodeURIComponent(state)}`
      : "/bot-provisioning-jobs",
  );

export const getProvisioningJob = (jobReference: string) =>
  provisioningRequest<BotProvisioningJob>(
    `/bot-provisioning-jobs/${encodeURIComponent(jobReference)}`,
  );

export const enqueueProvisioningJob = (payload: {
  entitlement_reference: string;
  release_id?: number | null;
}) =>
  provisioningRequest<BotProvisioningJob>("/bot-provisioning-jobs", {
    method: "POST",
    body: JSON.stringify(payload),
  });

export const cancelProvisioningJob = (jobReference: string) =>
  provisioningRequest<BotProvisioningJobCancel>(
    `/bot-provisioning-jobs/${encodeURIComponent(jobReference)}/cancel`,
    { method: "POST", body: JSON.stringify({}) },
  );
