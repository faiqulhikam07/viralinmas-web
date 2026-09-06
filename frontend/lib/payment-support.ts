import {
  API_BASE_URL,
  ApiResponse,
} from "@/lib/api";


export type SupportTicketStatus =
  | "open"
  | "replied"
  | "closed";


export type PaymentSupportTicket = {
  id: number;
  user_id: number;

  first_name: string;
  username: string | null;

  topic: string;
  message: string;

  status: SupportTicketStatus;

  created_at: string;
  replied_at: string | null;
  updated_at: string;

  legacy_owner_message_count:
    number;
};


export type SupportTicketListResponse =
  ApiResponse<PaymentSupportTicket[]>;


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


export function getSupportTickets(
  input: {
    status?: SupportTicketStatus;
    q?: string;
    limit?: number;
    offset?: number;
  } = {}
) {
  const params =
    new URLSearchParams();

  if (input.status) {
    params.set(
      "status",
      input.status
    );
  }

  if (input.q?.trim()) {
    params.set(
      "q",
      input.q.trim()
    );
  }

  params.set(
    "limit",
    String(
      input.limit ?? 50
    )
  );

  params.set(
    "offset",
    String(
      input.offset ?? 0
    )
  );

  return request<
    PaymentSupportTicket[]
  >(
    `/payment/support?${params.toString()}`
  );
}


export function getSupportTicket(
  ticketId: number
) {
  return request<
    PaymentSupportTicket
  >(
    `/payment/support/${ticketId}`
  );
}
