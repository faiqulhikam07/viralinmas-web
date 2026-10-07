const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://localhost:8000/api/v1";

type ApiResponse<T> = {
  success: boolean;
  data: T;
  meta: Record<string, unknown>;
};

export type PaymentStatus =
  | "INITIATED"
  | "PENDING"
  | "PAID"
  | "FAILED"
  | "CANCELLED"
  | "EXPIRED";

export type CommercePayment = {
  id: number;
  payment_reference: string;
  order_id: number;
  order_reference: string;
  provider_code: string;
  provider_payment_id: string | null;
  amount: number;
  currency: string;
  status: PaymentStatus;
  expires_at: string | null;
  paid_at: string | null;
  cancelled_at: string | null;
  created_at: string;
  updated_at: string;
};

async function paymentRequest<T>(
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

export const listPayments = (params?: {
  order_id?: number;
  status?: PaymentStatus | "";
}) => {
  const query = new URLSearchParams();
  if (params?.order_id) query.set("order_id", String(params.order_id));
  if (params?.status) query.set("status", params.status);
  const suffix = query.toString();
  return paymentRequest<CommercePayment[]>(
    `/commerce/payments${suffix ? `?${suffix}` : ""}`,
  );
};

export const getPayment = (reference: string) =>
  paymentRequest<CommercePayment>(
    `/commerce/payments/${encodeURIComponent(reference)}`,
  );

export type ManualReview = {
  payment_reference: string; order_id: number; method: string;
  payment_status: PaymentStatus; review_status: string;
  proof_available: boolean; proof_sha256: string | null;
  submitted_at: string | null; decided_at: string | null;
  decision_reason: string | null;
};

export const listManualReviews = () =>
  paymentRequest<ManualReview[]>("/commerce/manual-payments");

export const getManualReview = (reference: string) =>
  paymentRequest<ManualReview>(`/commerce/manual-payments/${encodeURIComponent(reference)}`);

export const decideManual = (reference: string, action: "approve" | "reject", owner_password: string, reason: string) =>
  paymentRequest<ManualReview>(`/commerce/manual-payments/${encodeURIComponent(reference)}/${action}`, {
    method: "POST", body: JSON.stringify({ owner_password, reason }),
  });

export async function getManualProof(reference: string): Promise<Blob> {
  const response = await fetch(`${API_BASE_URL}/commerce/manual-payments/${encodeURIComponent(reference)}/proof`, {
    credentials: "include", cache: "no-store",
  });
  if (!response.ok) throw new Error("Bukti tidak dapat dibuka.");
  return response.blob();
}

export function rupiah(value: number | null | undefined): string {
  return new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency: "IDR",
    maximumFractionDigits: 0,
  }).format(value ?? 0);
}