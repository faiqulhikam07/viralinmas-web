const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

type ApiResponse<T> = { success: boolean; data: T; meta: Record<string, unknown> };

export type GlobalPaymentMethods = {
  qris_enabled: boolean;
  dana_enabled: boolean;
  qris_ready: boolean;
  dana_ready: boolean;
  qris_available: boolean;
  dana_available: boolean;
  gateway_available: boolean;
};

async function paymentSettingsRequest(
  init: RequestInit = {},
): Promise<ApiResponse<GlobalPaymentMethods>> {
  const res = await fetch(`${API_BASE_URL}/commerce/payment-methods`, {
    ...init,
    credentials: "include",
    cache: "no-store",
    headers: { "Content-Type": "application/json", ...(init.headers ?? {}) },
  });
  if (!res.ok) {
    const data = (await res.json().catch(() => null)) as { detail?: string } | null;
    throw new Error(data?.detail ?? `Pengaturan pembayaran gagal (${res.status}).`);
  }
  return res.json();
}

export const getGlobalPaymentMethods = () => paymentSettingsRequest();

export const updateGlobalPaymentMethods = (input: {
  qris_enabled: boolean;
  dana_enabled: boolean;
  owner_password: string;
  reason: string;
  confirmation: "UBAH";
}) => paymentSettingsRequest({ method: "PUT", body: JSON.stringify(input) });
