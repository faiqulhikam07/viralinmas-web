import {
  API_BASE_URL,
  ApiResponse,
} from "@/lib/api";

export type PaymentTransactionDecisionReadiness = {
  transaction_id: number;
  transaction_code: string | null;
  status: string | null;
  package_type: string | null;
  item_count: number;
  package_ids: number[];
  can_approve: boolean;
  can_reject: boolean;
  approve_blockers: string[];
  reject_blockers: string[];
  active_action_id: number | null;
  active_action_status: string | null;
  active_action_decision: string | null;
  execution_mode: "worker_gated";
};

export type PaymentTransactionDecisionAction = {
  action_id: number;
  action_type: string;
  action_status: string;
  decision: "approve" | "reject";
  transaction_id: number;
  transaction_code: string;
  user_id: number;
  environment: string;
  execution_enabled: boolean;
  worker_ready: boolean;
  reason: string | null;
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
    const error = (await response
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

export const getPaymentTransactionDecisionReadiness = (
  transactionId: number
) =>
  request<PaymentTransactionDecisionReadiness>(
    `/payment/transactions/${transactionId}/decision-readiness`
  );

export const queuePaymentTransactionApprove = (
  transactionId: number,
  ownerPassword: string
) =>
  request<PaymentTransactionDecisionAction>(
    `/payment/transactions/${transactionId}/approve`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        confirmation: "APPROVE",
        owner_password: ownerPassword,
      }),
    }
  );

export const queuePaymentTransactionReject = (
  transactionId: number,
  reason: string,
  ownerPassword: string
) =>
  request<PaymentTransactionDecisionAction>(
    `/payment/transactions/${transactionId}/reject`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        confirmation: "REJECT",
        reason,
        owner_password: ownerPassword,
      }),
    }
  );
