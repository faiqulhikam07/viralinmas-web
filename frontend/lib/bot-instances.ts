const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://localhost:8000/api/v1";

type ApiResponse<T> = {
  success: boolean;
  data: T;
  meta: Record<string, unknown>;
};

export type BotInstanceOwnership = "customer" | "internal";

export type BotInstanceDefinition = {
  id: number;
  key: string;
  product_id: number;
  product_slug: string;
  product_name: string;
  is_active: boolean;
  current_release: BotInstanceRelease | null;
  created_at: string;
  updated_at: string;
};

export type BotInstanceRelease = {
  id: number;
  definition_id: number;
  version: string;
  is_current: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type BotInstance = {
  id: number;
  instance_key: string;
  definition_id: number;
  definition_key: string;
  release_id: number | null;
  release_version: string | null;
  selected_release_active: boolean | null;
  current_release_id: number | null;
  current_release_version: string | null;
  release_state: "UNASSIGNED" | "CURRENT" | "NON_CURRENT" | "INACTIVE_SELECTED";
  ownership: BotInstanceOwnership;
  customer_id: number | null;
  customer_telegram_user_id: number | null;
  customer_telegram_username: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type CreateBotInstance = {
  instance_key: string;
  definition_id: number;
  release_id?: number | null;
  ownership: BotInstanceOwnership;
  customer_id?: number | null;
};

export type BotInstanceLifecycle = {
  id: number;
  is_active: boolean;
  changed: boolean;
};

export type BotInstanceReleaseAssignment = {
  id: number;
  release_id: number;
  release_version: string;
  changed: boolean;
};

export type BotInstanceReleaseHistory = {
  id: number;
  bot_instance_id: number;
  definition_id: number;
  from_release_id: number | null;
  from_release_version: string | null;
  to_release_id: number | null;
  to_release_version: string | null;
  changed_by_admin_id: number;
  created_at: string;
};

async function botInstanceRequest<T>(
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

export const listBotInstances = () =>
  botInstanceRequest<BotInstance[]>("/bot-instances");

export const getBotInstance = (id: number) =>
  botInstanceRequest<BotInstance>(`/bot-instances/${id}`);

export const createBotInstance = (payload: CreateBotInstance) =>
  botInstanceRequest<BotInstance>("/bot-instances", {
    method: "POST",
    body: JSON.stringify(payload),
  });

export const changeBotInstanceLifecycle = (id: number, isActive: boolean) =>
  botInstanceRequest<BotInstanceLifecycle>(`/bot-instances/${id}/lifecycle`, {
    method: "POST",
    body: JSON.stringify({ is_active: isActive }),
  });

export const assignBotInstanceRelease = (id: number, releaseId: number) =>
  botInstanceRequest<BotInstanceReleaseAssignment>(`/bot-instances/${id}/release`, {
    method: "POST",
    body: JSON.stringify({ release_id: releaseId }),
  });

export const listBotInstanceReleaseHistory = (id: number) =>
  botInstanceRequest<BotInstanceReleaseHistory[]>(
    `/bot-instances/${id}/release-history`,
  );

export const listBotInstanceDefinitions = () =>
  botInstanceRequest<BotInstanceDefinition[]>("/bot-definitions");

export const listBotInstanceReleases = (definitionId: number) =>
  botInstanceRequest<BotInstanceRelease[]>(
    `/bot-definitions/${definitionId}/releases`,
  );
