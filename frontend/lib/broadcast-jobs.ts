import {
  API_BASE_URL,
  ApiResponse,
} from "@/lib/api";


export type BroadcastAudience =
  | "all_users"
  | "active_members"
  | "pending"
  | "package";


export type BroadcastJobStatus =
  | "planned"
  | "processing"
  | "completed"
  | "failed"
  | "cancelled";


export type BroadcastJob = {
  id: number;
  template_id: number;

  audience: BroadcastAudience;
  audience_package_id: number | null;
  status: BroadcastJobStatus;

  template_name: string;
  media_type: string;

  target_count: number;
  sent_count: number;
  failed_count: number;
  skipped_count: number;

  created_by: number | null;
  execution_requested_by: number | null;
  reason: string;

  created_at: string;
  execution_requested_at: string | null;
  started_at: string | null;
  completed_at: string | null;
  cancelled_at: string | null;
};


async function request<T>(
  path: string,
  init: RequestInit = {}
): Promise<ApiResponse<T>> {
  const response = await fetch(
    `${API_BASE_URL}${path}`,
    {
      ...init,
      credentials: "include",
      cache: "no-store",
    }
  );

  if (!response.ok) {
    const error =
      (await response
        .json()
        .catch(() => null)) as {
        detail?: string;
      } | null;

    throw new Error(
      error?.detail ??
        `Request failed (${response.status})`
    );
  }

  return response.json();
}


export function getBroadcastJobs() {
  return request<BroadcastJob[]>(
    "/payment/broadcast/jobs"
  );
}


export function planBroadcastJob(input: {
  template_id: number;
  audience: BroadcastAudience;
  audience_package_id?: number | null;
  reason: string;
  idempotency_key: string;
}) {
  return request<BroadcastJob>(
    "/payment/broadcast/jobs",
    {
      method: "POST",

      headers: {
        "Content-Type":
          "application/json",
      },

      body: JSON.stringify({
        ...input,

        audience_package_id:
          input.audience === "package"
            ? input.audience_package_id
              ?? null
            : null,

        confirmation: "PLAN",
      }),
    }
  );
}


export function cancelBroadcastJob(
  jobId: number,
  reason: string
) {
  return request<BroadcastJob>(
    `/payment/broadcast/jobs/${jobId}/cancel`,
    {
      method: "POST",

      headers: {
        "Content-Type":
          "application/json",
      },

      body: JSON.stringify({
        reason,
        confirmation: "CANCEL",
      }),
    }
  );
}


export function dispatchBroadcastJob(
  jobId: number,
  reason: string
) {
  return request<BroadcastJob>(
    `/payment/broadcast/jobs/${jobId}/dispatch`,
    {
      method: "POST",

      headers: {
        "Content-Type":
          "application/json",
      },

      body: JSON.stringify({
        reason,
        confirmation: "SEND",
      }),
    }
  );
}
