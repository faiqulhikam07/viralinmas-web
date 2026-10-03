import {
  API_BASE_URL,
  ApiResponse,
} from "@/lib/api";

export type ManualSaleResult = {
  request_id: string;
  replayed: boolean;
  transaction: {
    id: number;
    user_id: number | null;
    package_type: string | null;
    package_label: string | null;
    harga_bayar: number | null;
    promo_used: string | null;
    status: string | null;
    created_at: string | null;
    transaction_code: string | null;
    source: string | null;
    created_by: number | null;
  };
  action: {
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
};

export type ManualSalePayload = {
  request_id: string;
  user_id: number;
  package_id: number;
  amount: number;
  owner_note?: string | null;
  owner_password: string;
  proof_file_id?: string | null;
};

export type ManualClaimCreateResult = {
  request_id: string;
  replayed: boolean;
  claim: {
    claim_code: string;
    package_id: number;
    package_name_snapshot: string;
    amount: number;
    owner_id: number;
    customer_note: string | null;
    status: string;
    claimed_user_id: number | null;
    transaction_code: string | null;
    created_at: string | null;
    updated_at: string | null;
  };
};

export type ManualClaimCreatePayload = {
  request_id: string;
  package_id: number;
  amount: number;
  customer_note?: string | null;
  owner_password: string;
};

export type ManualClaimRedeemResult = ManualSaleResult & {
  claim: ManualClaimCreateResult["claim"];
};

export type ManualClaimRedeemPayload = {
  request_id: string;
  user_id: number;
  owner_note?: string | null;
  owner_password: string;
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

export function createManualSale(payload: ManualSalePayload) {
  return request<ManualSaleResult>("/payment/manual-sales", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function createManualClaim(payload: ManualClaimCreatePayload) {
  return request<ManualClaimCreateResult>("/payment/manual-claims", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function redeemManualClaim(
  claimCode: string,
  payload: ManualClaimRedeemPayload
) {
  return request<ManualClaimRedeemResult>(
    `/payment/manual-claims/${encodeURIComponent(claimCode)}/redeem`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }
  );
}

export function newRequestId(prefix: string) {
  const rand =
    typeof crypto !== "undefined" && "randomUUID" in crypto
      ? crypto.randomUUID().replace(/-/g, "").slice(0, 12)
      : String(Date.now());
  return `${prefix}-${Date.now().toString(36)}-${rand}`;
}
