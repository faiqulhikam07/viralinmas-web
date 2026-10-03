import {
  API_BASE_URL,
  ApiResponse,
} from "@/lib/api";

export type RejoinPendingData = {
  package_id: number | null;
  status: string;
  reason: string | null;
  requested_at: string | null;
  selected_pkgs: number[];
  owner_selected_pkgs: number[];
  eligible_package_ids: number[];
  request_source: string | null;
  request_code: string | null;
  photo_id: string | null;
};

export type RejoinPendingItem = {
  user_id: number;
  data: RejoinPendingData;
  created_at: string | null;
  updated_at: string | null;
};

export type RejoinPendingDetail = {
  user_id: number;
  data: RejoinPendingData;
  package_exists: boolean;
  package_name: string | null;
  package_group_id: number | null;
  package_names: string[];
  package_group_ids: number[];
  user_blocked: boolean;
  current_entitlement_statuses: Record<number, string | null>;
  current_entitlement_active_map: Record<number, boolean>;
  has_existing_personal_invites: Record<number, boolean>;
  existing_invite_valid_map: Record<number, boolean>;
  can_approve: boolean;
  can_reject: boolean;
  blockers: string[];
  created_at: string | null;
  updated_at: string | null;
};

export type RejoinActionResult = {
  user_id: number;
  decision: "approve" | "reject";
  status: string;
  message: string;
  personal_invite_link_ids: number[];
  telegram_action_ids: number[];
  link_reused_map: Record<number, boolean>;
};

async function request<T>(
  path: string,
  init: RequestInit = {}
): Promise<ApiResponse<T>> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    credentials: "include",
    cache: "no-store",
  });

  if (!response.ok) {
    const error = (await response.json().catch(() => null)) as {
      detail?: string;
    } | null;

    throw new Error(
      error?.detail ?? `Request failed (${response.status})`
    );
  }

  return response.json();
}

export function getRejoinPendingList() {
  return request<{ items: RejoinPendingItem[]; total: number }>(
    "/payment/rejoin/pending"
  );
}

export function getRejoinAll(status?: string) {
  const q = status ? `?status=${encodeURIComponent(status)}` : "";
  return request<{ items: RejoinPendingItem[]; total: number }>(
    `/payment/rejoin/all${q}`
  );
}

export function getRejoinDetail(userId: number) {
  return request<RejoinPendingDetail>(`/payment/rejoin/${userId}`);
}

export function approveRejoin(userId: number, ownerPassword: string) {
  return request<RejoinActionResult>(`/payment/rejoin/${userId}/approve`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ confirmation: "APPROVE", owner_password: ownerPassword }),
  });
}

export function rejectRejoin(
  userId: number,
  reason: string,
  ownerPassword: string
) {
  return request<RejoinActionResult>(`/payment/rejoin/${userId}/reject`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      confirmation: "REJECT",
      reason,
      owner_password: ownerPassword,
    }),
  });
}