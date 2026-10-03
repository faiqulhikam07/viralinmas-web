import {
  API_BASE_URL,
  ApiResponse,
} from "@/lib/api";


// READ contract: nilai legacy `pending` dan `package` tetap ada supaya
// historical broadcast job, detail, dan recipient snapshot lama tetap
// dapat ditampilkan tanpa error (PAY-022).
export type BroadcastAudience =
  | "all_users"
  | "active_members"
  | "pending"
  | "package"
  | "channel_group";


// WRITE contract: hanya dua audience ini yang boleh dipakai untuk NEW
// broadcast job. `pending` dan `package` ditolak backend (422).
export type BroadcastPlanAudience =
  | "all_users"
  | "active_members"
  | "channel_group";


export const BROADCAST_AUDIENCE_LABELS: Record<
  BroadcastAudience,
  string
> = {
  all_users: "Semua User Bot",
  active_members: "Semua User / Member VIP",
  // Label legacy: nilai ini hanya muncul pada job historis.
  pending: "Pending (legacy)",
  package: "Package (legacy)",
  channel_group: "Channel / Grup",
};


export function broadcastAudienceLabel(
  audience: BroadcastAudience
): string {
  return (
    BROADCAST_AUDIENCE_LABELS[audience]
    ?? audience
  );
}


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
  target_fingerprint: string | null;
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
        detail?: unknown;
      } | null;

    const detail = error?.detail;
    const message = typeof detail === "string"
      ? detail
      : detail && typeof detail === "object" && "message" in detail
        ? String((detail as { message: unknown }).message)
        : `Request failed (${response.status})`;
    throw new Error(message);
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
  audience: BroadcastPlanAudience;
  reason: string;
  idempotency_key: string;
  chat_ids?: number[];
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

        confirmation: "PLAN",
      }),
    }
  );
}


export type BroadcastChatTarget = {
  chat_id: number | null;
  title: string;
  chat_type: string;
  username: string | null;
  reachable: boolean;
  bot_status: string;
  bot_is_admin: boolean;
  can_invite_users: boolean;
  can_promote_members: boolean;
  can_post_messages: boolean;
  sources: { type: string; id: number | string }[];
  eligible: boolean;
  reason_code: string;
  reason: string;
  verified_at: string;
};


export function getBroadcastChatTargets() {
  return request<BroadcastChatTarget[]>(
    "/payment/broadcast/jobs/chat-targets"
  );
}


export function cancelBroadcastJob(
  jobId: number,
  reason: string,
  ownerPassword: string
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
        owner_password: ownerPassword,
      }),
    }
  );
}


export function dispatchBroadcastJob(
  jobId: number,
  reason: string,
  ownerPassword: string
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
        owner_password: ownerPassword,
      }),
    }
  );
}
