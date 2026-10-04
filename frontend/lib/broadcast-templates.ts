import {
  API_BASE_URL,
  ApiResponse,
} from "@/lib/api";


export type BroadcastMediaType =
  | "text"
  | "photo"
  | "video";


export type BroadcastTemplate = {
  id: number;
  name: string;

  media_type:
    BroadcastMediaType;

  file_id: string | null;
  caption: string;

  button_text: string | null;
  button_url: string | null;

  legacy_created_by: number | null;

  created_at: string;
  updated_at: string;
};


export type BroadcastTemplateMutation = {
  name: string;

  media_type:
    BroadcastMediaType;

  file_id: string | null;
  caption: string;

  button_text: string | null;
  button_url: string | null;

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


export function getBroadcastTemplates() {
  return request<
    BroadcastTemplate[]
  >(
    "/payment/broadcast/templates"
  );
}


export function createBroadcastTemplate(
  input: BroadcastTemplateMutation
) {
  return request<BroadcastTemplate>(
    "/payment/broadcast/templates",
    {
      method: "POST",

      headers: {
        "Content-Type":
          "application/json",
      },

      body: JSON.stringify({
        ...input,
        confirmation:
          "BROADCAST",
      }),
    }
  );
}


export function updateBroadcastTemplate(
  templateId: number,
  input: BroadcastTemplateMutation & {
    owner_password: string;
  }
) {
  return request<BroadcastTemplate>(
    `/payment/broadcast/templates/${templateId}`,
    {
      method: "PUT",

      headers: {
        "Content-Type":
          "application/json",
      },

      body: JSON.stringify({
        ...input,
        confirmation:
          "BROADCAST",
      }),
    }
  );
}
