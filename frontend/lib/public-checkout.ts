const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://localhost:8000/api/v1";

type ApiResponse<T> = {
  success: boolean;
  data: T;
  meta: Record<string, unknown>;
};

export type PublicCheckoutItem = {
  product_slug: string;
  plan_slug: string;
  offer_slug: string;
  product_name: string;
  plan_name: string;
  offer_name: string;
  offer_type: string;
  quantity: number;
  unit_amount: number;
  line_total: number;
};

export type PublicCheckout = {
  order_reference: string;
  order_status: string;
  payment_reference: string;
  payment_status: string;
  provider_code: string;
  currency: string;
  total_amount: number;
  checkout_url: string | null;
  expires_at: string | null;
  paid_at: string | null;
  item: PublicCheckoutItem;
  replayed: boolean;
  manual_instructions: string | null;
  manual_qris_image_url: string | null;
  manual_review_status: string | null;
};

export class PublicCheckoutError extends Error {
  status: number;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = "PublicCheckoutError";
    this.status = status;
  }
}

async function checkoutRequest<T>(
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
    const body = (await response.json().catch(() => null)) as {
      detail?: string;
    } | null;
    throw new PublicCheckoutError(
      response.status,
      body?.detail ?? `Checkout gagal (${response.status}).`,
    );
  }
  return response.json();
}

export function createPublicCheckout(input: {
  product_slug: string;
  offer_slug: string;
  request_id: string;
}) {
  return checkoutRequest<PublicCheckout>("/checkout", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export type AvailableManualMethods = { methods: Array<"QRIS" | "DANA"> };

export function getAvailableManualMethods(productSlug: string, offerSlug: string) {
  return checkoutRequest<AvailableManualMethods>(
    `/checkout/manual-methods?product_slug=${encodeURIComponent(productSlug)}&offer_slug=${encodeURIComponent(offerSlug)}`
  );
}

export function createManualCheckout(input: {
  product_slug: string; offer_slug: string; request_id: string; method: "QRIS" | "DANA";
}) {
  return checkoutRequest<PublicCheckout>("/checkout/manual", {
    method: "POST", body: JSON.stringify(input),
  });
}

export async function uploadManualProof(reference: string, file: File) {
  if (!["image/png", "image/jpeg", "application/pdf"].includes(file.type) || file.size === 0 || file.size > 2 * 1024 * 1024) {
    throw new Error("Bukti harus PNG, JPEG, atau PDF (maksimal 2 MB).");
  }
  return checkoutRequest<{ review_status: string }>(
    `/customer/payments/${encodeURIComponent(reference)}/proof`,
    { method: "POST", headers: { "Content-Type": file.type }, body: file },
  );
}

export function getPublicCheckout(orderReference: string) {
  return checkoutRequest<PublicCheckout>(
    `/checkout/${encodeURIComponent(orderReference)}`,
  );
}
