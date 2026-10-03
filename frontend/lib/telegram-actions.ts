import {
  API_BASE_URL,
  ApiResponse,
} from "@/lib/api";


export type TelegramAction = {
  id: number;

  action_type: string;
  bot_key: string;

  user_id: number;
  chat_id: number | null;

  package_id: number | null;
  package_name: string | null;

  membership_action: string | null;

  status: string;
  attempt_count: number;

  last_error: string | null;

  idempotency_key: string;

  payload: Record<
    string,
    unknown
  >;

  result:
    | Record<
        string,
        unknown
      >
    | null;

  created_by: number | null;

  created_at: string;
  processed_at: string | null;
};


export type TelegramActionSummary = {
  total: number;

  planned: number;
  processing: number;

  completed: number;
  failed: number;

  cancelled: number;
};


export type TelegramActionList = {
  items: TelegramAction[];

  total: number;

  page: number;
  page_size: number;

  total_pages: number;
};


async function request<T>(
  path: string,
  init: RequestInit = {}
): Promise<ApiResponse<T>> {
  const response = await fetch(
    `${API_BASE_URL}${path}`,
    {
      ...init,

      credentials:
        "include",

      cache:
        "no-store",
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


export function getTelegramActionSummary() {
  return request<TelegramActionSummary>(
    "/telegram-actions/summary"
  );
}


export function getTelegramActions(
  options: {
    status?: string;
    membershipAction?: string;
    userId?: string;
    page?: number;
    pageSize?: number;
  } = {}
) {
  const params =
    new URLSearchParams();

  if (options.status) {
    params.set(
      "status",
      options.status
    );
  }

  if (
    options.membershipAction
  ) {
    params.set(
      "membership_action",
      options.membershipAction
    );
  }

  if (options.userId) {
    params.set(
      "user_id",
      options.userId
    );
  }

  params.set(
    "page",
    String(
      options.page ?? 1
    )
  );

  params.set(
    "page_size",
    String(
      options.pageSize ?? 20
    )
  );

  return request<TelegramActionList>(
    `/telegram-actions?${params.toString()}`
  );
}


export function getTelegramAction(
  actionId: number
) {
  return request<TelegramAction>(
    `/telegram-actions/${actionId}`
  );
}


export function cancelTelegramAction(
  actionId: number,
  reason: string,
  ownerPassword: string
) {
  return request<TelegramAction>(
    `/telegram-actions/${actionId}/cancel`,
    {
      method: "POST",

      headers: {
        "Content-Type":
          "application/json",
      },

      body: JSON.stringify({
        confirmation:
          "CANCEL",

        reason,

        owner_password:
          ownerPassword,
      }),
    }
  );
}


export function retryTelegramAction(
  actionId: number,
  reason: string,
  ownerPassword: string
) {
  return request<TelegramAction>(
    `/telegram-actions/${actionId}/retry`,
    {
      method: "POST",

      headers: {
        "Content-Type":
          "application/json",
      },

      body: JSON.stringify({
        confirmation:
          "RETRY",

        reason,

        owner_password:
          ownerPassword,
      }),
    }
  );
}


export type TelegramTransactionRecoveryResolution =
  | "DELIVERED"
  | "NOT_DELIVERED";


export function recoverTelegramTransactionAction(
  actionId: number,
  input: {
    resolution: TelegramTransactionRecoveryResolution;
    reason: string;
    telegramMessageId?: number | null;
    telegramChatId?: number | null;
    ownerPassword: string;
  }
) {
  return request<TelegramAction>(
    `/telegram-actions/${actionId}/transaction-recovery`,
    {
      method: "POST",

      headers: {
        "Content-Type":
          "application/json",
      },

      body: JSON.stringify({
        confirmation:
          "RECOVER",

        resolution:
          input.resolution,

        reason:
          input.reason,

        telegram_message_id:
          input.telegramMessageId ??
          null,

        telegram_chat_id:
          input.telegramChatId ??
          null,

        owner_password:
          input.ownerPassword,
      }),
    }
  );
}