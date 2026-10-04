import { API_BASE_URL, ApiResponse } from "@/lib/api";

export type PaymentTalent = {
  id: number;
  nama: string;
  vs_enabled: boolean;
  created_at: string;
  updated_at: string;
};

async function request<T>(path: string, init: RequestInit = {}): Promise<ApiResponse<T>> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init, credentials: "include", cache: "no-store",
  });
  if (!response.ok) {
    const error = (await response.json().catch(() => null)) as { detail?: string } | null;
    throw new Error(error?.detail ?? `Request failed (${response.status})`);
  }
  return response.json();
}

export const getPaymentTalents = () => request<PaymentTalent[]>("/payment/talents");

export const createPaymentTalent = (input: {
  id: number;
  nama: string;
  vs_enabled: boolean;
  owner_password: string;
}) =>
  request<PaymentTalent>("/payment/talents", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(input),
  });

export const updatePaymentTalent = (
  id: number,
  input: { nama: string; vs_enabled: boolean; owner_password: string }
) =>
  request<PaymentTalent>(`/payment/talents/${id}`, {
    method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(input),
  });

export const deletePaymentTalent = (id: number, ownerPassword: string) =>
  request<{ deleted: boolean; id: number }>(`/payment/talents/${id}`, {
    method: "DELETE",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ owner_password: ownerPassword }),
  });
