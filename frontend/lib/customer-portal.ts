const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://localhost:8000/api/v1";

type ApiResponse<T> = {
  success: boolean;
  data: T;
  meta: Record<string, unknown>;
};

export type CustomerMe = {
  id: number;
  telegram_user_id: number;
  telegram_username: string | null;
  email: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type CustomerOrderItem = {
  product_slug: string;
  plan_slug: string;
  offer_slug: string;
  product_name: string;
  plan_name: string;
  offer_name: string;
  offer_type: string;
  duration_days: number | null;
  quantity: number;
  unit_amount: number;
  line_total: number;
};

export type CustomerOrder = {
  order_reference: string;
  status: string;
  currency: string;
  subtotal_amount: number;
  total_amount: number;
  submitted_at: string | null;
  cancelled_at: string | null;
  created_at: string;
  updated_at: string;
  items: CustomerOrderItem[];
};

export type CustomerPayment = {
  payment_reference: string;
  order_reference: string;
  provider_code: string;
  amount: number;
  currency: string;
  status: string;
  expires_at: string | null;
  paid_at: string | null;
  cancelled_at: string | null;
  created_at: string;
  updated_at: string;
};

export type CustomerSourceRelease = {
  release_reference: string;
  version: string;
  status: "ACTIVE" | "RETIRED" | string;
  released_at: string;
  checksum_sha256: string | null;
  download_available: boolean;
  download_url: string | null;
};

export type CustomerSourceEntitlement = {
  entitlement_reference: string;
  purchase_reference: string;
  order_reference: string;
  product_slug: string;
  product_name: string;
  plan_slug: string;
  plan_name: string;
  offer_slug: string;
  offer_name: string;
  entitlement_type: "SOURCE_CODE" | string;
  entitlement_status: "ACTIVE" | "REVOKED" | string;
  purchase_status: "PAID" | string;
  purchased_at: string;
  granted_at: string;
  releases: CustomerSourceRelease[];
};

export type CustomerRentalEntitlement = {
  entitlement_reference: string;
  purchase_reference: string;
  order_reference: string;
  product_slug: string;
  product_name: string;
  plan_slug: string;
  plan_name: string;
  offer_slug: string;
  offer_name: string;
  entitlement_status: "ACTIVE" | "EXPIRED" | string;
  duration_days: number;
  purchased_at: string;
  starts_at: string;
  expires_at: string;
};

export type TelegramLoginRequest = {
  challenge: string;
  start_parameter: string;
  expires_at: string;
};

export type TelegramLoginStatus = {
  status: "PENDING" | "VERIFIED" | "EXPIRED" | "CONSUMED" | string;
  expires_at: string;
};

export class CustomerPortalRequestError extends Error {
  status: number;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = "CustomerPortalRequestError";
    this.status = status;
  }
}

async function customerPortalRequest<T>(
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
    const error = (await response
      .json()
      .catch(() => null)) as { detail?: string } | null;

    throw new CustomerPortalRequestError(
      response.status,
      error?.detail ?? `Request failed (${response.status})`,
    );
  }

  return response.json();
}

export function getCustomerMe() {
  return customerPortalRequest<CustomerMe>("/customer/me");
}

export function requestCustomerTelegramLogin() {
  return customerPortalRequest<TelegramLoginRequest>(
    "/customer/auth/telegram/request",
    { method: "POST", body: JSON.stringify({}) },
  );
}

export function getCustomerTelegramLoginStatus(challenge: string) {
  return customerPortalRequest<TelegramLoginStatus>(
    `/customer/auth/telegram/status?challenge=${encodeURIComponent(challenge)}`,
  );
}

export function exchangeCustomerTelegramLogin(challenge: string) {
  return customerPortalRequest<{ customer: CustomerMe; expires_at: string }>(
    "/customer/auth/telegram/exchange",
    { method: "POST", body: JSON.stringify({ challenge }) },
  );
}

export function listCustomerOrders(params?: {
  status?: string;
}) {
  const query = new URLSearchParams();
  if (params?.status) query.set("status", params.status);
  const suffix = query.toString();
  return customerPortalRequest<CustomerOrder[]>(
    `/customer/orders${suffix ? `?${suffix}` : ""}`,
  );
}

export function getCustomerOrder(reference: string) {
  return customerPortalRequest<CustomerOrder>(
    `/customer/orders/${encodeURIComponent(reference)}`,
  );
}

export function listCustomerPayments(params?: {
  status?: string;
  order_reference?: string;
}) {
  const query = new URLSearchParams();
  if (params?.status) query.set("status", params.status);
  if (params?.order_reference)
    query.set("order_reference", params.order_reference);
  const suffix = query.toString();
  return customerPortalRequest<CustomerPayment[]>(
    `/customer/payments${suffix ? `?${suffix}` : ""}`,
  );
}

export function getCustomerPayment(reference: string) {
  return customerPortalRequest<CustomerPayment>(
    `/customer/payments/${encodeURIComponent(reference)}`,
  );
}

export function listCustomerSourceEntitlements() {
  return customerPortalRequest<CustomerSourceEntitlement[]>(
    "/customer/entitlements",
  );
}

export function getCustomerSourceEntitlement(reference: string) {
  return customerPortalRequest<CustomerSourceEntitlement>(
    `/customer/entitlements/${encodeURIComponent(reference)}`,
  );
}

export function listCustomerRentalEntitlements() {
  return customerPortalRequest<CustomerRentalEntitlement[]>(
    "/customer/rentals",
  );
}

export function getCustomerRentalEntitlement(reference: string) {
  return customerPortalRequest<CustomerRentalEntitlement>(
    `/customer/rentals/${encodeURIComponent(reference)}`,
  );
}

export function customerDownloadUrl(path: string): string {
  const apiPath = path.startsWith("/api/v1") ? path.slice("/api/v1".length) : path;
  return `${API_BASE_URL}${apiPath}`;
}

export function logoutCustomer() {
  return customerPortalRequest<{ message: string }>(
    "/customer/auth/logout",
    { method: "POST" },
  );
}

export function rupiah(value: number | null | undefined): string {
  return new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency: "IDR",
    maximumFractionDigits: 0,
  }).format(value ?? 0);
}

export function formatDate(value: string | null): string {
  if (!value) return "-";
  return new Date(value).toLocaleString("id-ID", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function statusLabel(status: string): string {
  const map: Record<string, string> = {
    DRAFT: "Draft",
    AWAITING_PAYMENT: "Menunggu Pembayaran",
    PAID: "Lunas",
    CANCELLED: "Dibatalkan",
    EXPIRED: "Kedaluwarsa",
    INITIATED: "Diinisiasi",
    PENDING: "Menunggu",
    FAILED: "Gagal",
    ACTIVE: "Aktif",
    REVOKED: "Dicabut",
    RETIRED: "Dipensiunkan",
    SOURCE_CODE: "Source Code",
  };
  return map[status] ?? status;
}

export function providerLabel(providerCode: string): string {
  const normalized = providerCode.trim().toUpperCase();
  const map: Record<string, string> = {
    UNASSIGNED: "Belum ditentukan",
    DOKU_CHECKOUT_SANDBOX: "DOKU (Sandbox)",
    KLIKQRIS_MYPG_SANDBOX: "KlikQRIS MY PG (Sandbox)",
  };
  return map[normalized] ?? providerCode.replaceAll("_", " ");
}

export function statusPillClass(status: string): string {
  const paid = ["PAID", "COMPLETED", "APPROVED"];
  const pending = [
    "DRAFT",
    "AWAITING_PAYMENT",
    "INITIATED",
    "PENDING",
    "PROCESSING",
    "PLANNED",
  ];
  const failed = ["CANCELLED", "EXPIRED", "FAILED", "REJECTED"];
  if (paid.includes(status)) return "online";
  if (pending.includes(status)) return "pending";
  if (failed.includes(status)) return "offline";
  return "neutral";
}
