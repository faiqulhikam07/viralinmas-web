import {
  API_BASE_URL,
  ApiResponse,
} from "@/lib/api";


export type PaymentSettings = {
  id: number;

  maintenance_mode: boolean;

  dana_number: string | null;
  qris_file_id: string | null;
  banner_file_id: string | null;
  main_caption: string | null;

  created_at: string;
  updated_at: string;
};


export type PaymentSettingsUpdate = {
  maintenance_mode: boolean;

  dana_number: string | null;
  qris_file_id: string | null;
  banner_file_id: string | null;
  main_caption: string | null;

  reason: string;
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
        .catch(
          () => null
        )) as {
        detail?: string;
      } | null;

    throw new Error(
      error?.detail ??
        `Request failed (${response.status})`
    );
  }

  return response.json();
}


export function getPaymentSettings() {
  return request<PaymentSettings>(
    "/payment/settings"
  );
}


export function updatePaymentSettings(
  input: PaymentSettingsUpdate
) {
  return request<PaymentSettings>(
    "/payment/settings",
    {
      method: "PUT",

      headers: {
        "Content-Type":
          "application/json",
      },

      body: JSON.stringify({
        ...input,

        confirmation:
          "UPDATE",
      }),
    }
  );
}
