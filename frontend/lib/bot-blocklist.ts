import {
  API_BASE_URL,
  ApiResponse,
} from "@/lib/api";


export type BotBlocklistRecord = {
  id: number;

  user_id: number;
  username_snapshot:
    | string
    | null;

  reason: string;

  is_blocked: boolean;

  blocked_by:
    | number
    | null;

  blocked_at: string;

  unblocked_by:
    | number
    | null;

  unblocked_at:
    | string
    | null;

  source: string;

  created_at: string;
  updated_at: string;
};


export type BotBlockStatus = {
  user_id: number;

  record_exists: boolean;

  is_blocked: boolean;

  record:
    | BotBlocklistRecord
    | null;
};


export type BlockBotUserInput = {
  userId: number;

  username?:
    | string
    | null;

  reason: string;

  ownerPassword: string;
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


export function getBotBlockStatus(
  userId: number
) {
  return request<BotBlockStatus>(
    `/bot-blocklist/${userId}`
  );
}


export function blockBotUser(
  input: BlockBotUserInput
) {
  return request<BotBlockStatus>(
    "/bot-blocklist/block",
    {
      method: "POST",

      headers: {
        "Content-Type":
          "application/json",
      },

      body: JSON.stringify({
        user_id:
          input.userId,

        username:
          input.username ??
          null,

        reason:
          input.reason,

        confirmation:
          "BLOCK",

        owner_password:
          input.ownerPassword,
      }),
    }
  );
}


export function unblockBotUser(
  userId: number,
  reason: string,
  ownerPassword: string
) {
  return request<BotBlockStatus>(
    `/bot-blocklist/${userId}/unblock`,
    {
      method: "POST",

      headers: {
        "Content-Type":
          "application/json",
      },

      body: JSON.stringify({
        reason,

        confirmation:
          "UNBLOCK",

        owner_password:
          ownerPassword,
      }),
    }
  );
}