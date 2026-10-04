import {
  API_BASE_URL,
  ApiResponse,
} from "@/lib/api";

export type PaymentPromoType = "fixed" | "percent";

export type PaymentPromo = {
  kode: string;
  kuota: number | null;
  terpakai: number;
  harga: number | null;
  persen: number | null;
  type: PaymentPromoType;
  is_active: boolean;
};

export type PaymentPromoCreate = {
  kode: string;
  // Kuota wajib: promo tanpa kuota tidak dapat dipakai saat redemption.
  kuota: number;
  harga: number | null;
  persen: number | null;
  type: PaymentPromoType;
};

export type PaymentPromoUpdate = Omit<
  PaymentPromoCreate,
  "kode"
>;

export type PaymentPromoLifecycleUpdate = {
  is_active: boolean;
};

async function request<T>(
  path: string,
  init: RequestInit = {},
): Promise<ApiResponse<T>> {
  const response = await fetch(
    `${API_BASE_URL}${path}`,
    {
      ...init,
      credentials: "include",
      cache: "no-store",
    },
  );

  if (!response.ok) {
    const error = (await response
      .json()
      .catch(() => null)) as {
      detail?: string;
    } | null;

    throw new Error(
      error?.detail ??
        `Request failed (${response.status})`,
    );
  }

  return response.json();
}

export function getPaymentPromos() {
  return request<PaymentPromo[]>(
    "/payment/promos",
  );
}

export function getPaymentPromo(
  promoCode: string,
) {
  return request<PaymentPromo>(
    `/payment/promos/${encodeURIComponent(promoCode)}`,
  );
}

export function createPaymentPromo(
  input: PaymentPromoCreate,
) {
  return request<PaymentPromo>(
    "/payment/promos",
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(input),
    },
  );
}

/** Covered high-risk promo mutation: a fresh OWNER password is mandatory. */
export type PaymentPromoUpdateInput = PaymentPromoUpdate & {
  owner_password: string;
};

export type PaymentPromoLifecycleInput = PaymentPromoLifecycleUpdate & {
  owner_password: string;
};

export function updatePaymentPromo(
  promoCode: string,
  input: PaymentPromoUpdateInput,
) {
  return request<PaymentPromo>(
    `/payment/promos/${encodeURIComponent(promoCode)}`,
    {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(input),
    },
  );
}

export function updatePaymentPromoLifecycle(
  promoCode: string,
  input: PaymentPromoLifecycleInput,
) {
  return request<PaymentPromo>(
    `/payment/promos/${encodeURIComponent(promoCode)}/lifecycle`,
    {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(input),
    },
  );
}
