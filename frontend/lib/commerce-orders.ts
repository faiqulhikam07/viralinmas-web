const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://localhost:8000/api/v1";

type ApiResponse<T> = {
  success: boolean;
  data: T;
  meta: Record<string, unknown>;
};

export type OrderStatus =
  | "DRAFT"
  | "AWAITING_PAYMENT"
  | "PAID"
  | "CANCELLED"
  | "EXPIRED";

export type OrderItemInput = {
  product_id: number;
  plan_id: number;
  offer_id: number;
  quantity: number;
  unit_amount: number;
};

export type OrderItem = {
  id: number;
  product_id: number;
  plan_id: number;
  offer_id: number;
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

export type CommerceOrder = {
  id: number;
  order_reference: string;
  customer: {
    id: number;
    telegram_user_id: number;
    telegram_username: string | null;
  };
  status: OrderStatus;
  currency: string;
  subtotal_amount: number;
  total_amount: number;
  submitted_at: string | null;
  cancelled_at: string | null;
  created_at: string;
  updated_at: string;
  items: OrderItem[];
};

async function orderRequest<T>(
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

export function newRequestId(): string {
  if (
    typeof crypto !== "undefined" &&
    typeof crypto.randomUUID === "function"
  ) {
    return crypto.randomUUID();
  }
  return `req-${Date.now()}-${Math.floor(Math.random() * 1e9)}`;
}

export const listOrders = (params?: {
  customer_id?: number;
  status?: OrderStatus | "";
}) => {
  const query = new URLSearchParams();
  if (params?.customer_id) query.set("customer_id", String(params.customer_id));
  if (params?.status) query.set("status", params.status);
  const suffix = query.toString();
  return orderRequest<CommerceOrder[]>(
    `/commerce/orders${suffix ? `?${suffix}` : ""}`,
  );
};

export const getOrder = (id: number) =>
  orderRequest<CommerceOrder>(`/commerce/orders/${id}`);

export const createOrder = (payload: {
  customer_id: number;
  request_id: string;
  items: OrderItemInput[];
}) =>
  orderRequest<{ order: CommerceOrder; replayed: boolean }>(
    "/commerce/orders",
    { method: "POST", body: JSON.stringify(payload) },
  );

export const submitOrder = (id: number, ownerPassword: string) =>
  orderRequest<CommerceOrder>(`/commerce/orders/${id}/submit`, {
    method: "POST",
    body: JSON.stringify({ owner_password: ownerPassword }),
  });

export const cancelOrder = (id: number, ownerPassword: string) =>
  orderRequest<CommerceOrder>(`/commerce/orders/${id}/cancel`, {
    method: "POST",
    body: JSON.stringify({ owner_password: ownerPassword }),
  });

export function rupiah(value: number | null | undefined): string {
  return new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency: "IDR",
    maximumFractionDigits: 0,
  }).format(value ?? 0);
}
