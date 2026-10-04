import {
  API_BASE_URL,
  ApiResponse,
} from "@/lib/api";


export type PaymentVsConfig = {
  legacy_admin_id: number;

  caption: string;
  image_file_id: string;
  prices: unknown[];

  legacy_updated_at:
    string | null;

  created_at: string;
  updated_at: string;
};


export type PaymentVsConfigMutation = {
  caption: string;
  image_file_id: string;
  prices: unknown[];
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


export function getPaymentVsConfigs() {
  return request<
    PaymentVsConfig[]
  >(
    "/payment/vs-config"
  );
}


/** Covered high-risk VS config mutation: a fresh OWNER password is mandatory. */
export type PaymentVsConfigUpdateInput =
  PaymentVsConfigMutation & {
    owner_password: string;
  };

export function updatePaymentVsConfig(
  legacyAdminId: number,
  input: PaymentVsConfigUpdateInput
) {
  return request<
    PaymentVsConfig
  >(
    `/payment/vs-config/${legacyAdminId}`,
    {
      method: "PUT",

      headers: {
        "Content-Type":
          "application/json",
      },

      body: JSON.stringify({
        ...input,
        confirmation: "VCS",
      }),
    }
  );
}
