import {
  API_BASE_URL,
  ApiResponse,
} from "@/lib/api";


export type PaymentChannelPurpose =
  | "testimonial"
  | "connected";

export type PaymentChannelAccessType =
  | "public"
  | "private";

export type PaymentChannelStatus =
  | "unknown"
  | "active"
  | "inactive";


export type PaymentChannel = {
  id: number;
  name: string;

  purpose: PaymentChannelPurpose;

  access_type:
    PaymentChannelAccessType;

  chat_id: number | null;
  username: string | null;
  link: string | null;

  status: PaymentChannelStatus;

  last_checked_at: string | null;
  created_at: string;
  updated_at: string;
};


export type PaymentChannelMutation = {
  name: string;

  purpose: PaymentChannelPurpose;

  access_type:
    PaymentChannelAccessType;

  chat_id: number | null;
  username: string | null;
  link: string | null;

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


export function getPaymentChannels() {
  return request<PaymentChannel[]>(
    "/payment/channels"
  );
}


export function createPaymentChannel(
  input: PaymentChannelMutation
) {
  return request<PaymentChannel>(
    "/payment/channels",
    {
      method: "POST",

      headers: {
        "Content-Type":
          "application/json",
      },

      body: JSON.stringify({
        ...input,
        confirmation:
          "CHANNEL",
      }),
    }
  );
}


export function updatePaymentChannel(
  channelId: number,
  input: PaymentChannelMutation
) {
  return request<PaymentChannel>(
    `/payment/channels/${channelId}`,
    {
      method: "PUT",

      headers: {
        "Content-Type":
          "application/json",
      },

      body: JSON.stringify({
        ...input,
        confirmation:
          "CHANNEL",
      }),
    }
  );
}
