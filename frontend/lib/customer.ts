const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://localhost:8000/api/v1";

type ApiResponse<T> = {
  success: boolean;
  data: T;
  meta: Record<string, unknown>;
};

export type Customer = {
  id: number;
  telegram_user_id: number;
  telegram_username: string | null;
  email: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

async function customerRequest<T>(path: string): Promise<ApiResponse<T>> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    credentials: "include",
    cache: "no-store",
  });

  if (!response.ok) {
    const error = (await response.json().catch(() => null)) as {
      detail?: string;
    } | null;
    throw new Error(error?.detail ?? `Request failed (${response.status})`);
  }

  return response.json();
}

export const listCustomers = () =>
  customerRequest<Customer[]>("/customers");

export const getCustomer = (id: number) =>
  customerRequest<Customer>(`/customers/${id}`);
