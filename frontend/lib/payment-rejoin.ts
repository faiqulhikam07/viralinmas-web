import {
  API_BASE_URL,
  ApiResponse,
} from "@/lib/api";

export type RejoinPendingItem = {
  user_id: number;
  data: {
    package_id: number | null;
    status: string;
    reason: string | null;
    requested_at: string | null;
  };
  created_at: string | null;
  updated_at: string | null;
};

export type RejoinPendingDetail = {
  user_id: number;
  data: RejoinPendingItem["data"];
  package_exists: boolean;
  package_name: string | null;
  package_group_id: number | null;
  user_blocked: boolean;
  current_entitlement_status: string | null;
  current_entitlement_active: boolean;
  has_existing_personal_invite: boolean;
  existing_invite_valid: boolean;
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
  personal_invite_link_id: number | null;
  telegram_action_id: number | null;
  link_reused: boolean;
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

export function approveRejoin(userId: number) {
  return request<RejoinActionResult>(`/payment/rejoin/${userId}/approve`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ confirmation: "APPROVE" }),
  });
}

export function rejectRejoin(userId: number, reason: string) {
  return request<RejoinActionResult>(`/payment/rejoin/${userId}/reject`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ confirmation: "REJECT", reason }),
  });
}
