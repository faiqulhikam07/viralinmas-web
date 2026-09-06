import {
  API_BASE_URL,
  ApiResponse,
} from "@/lib/api";


export type PersonalInviteLink = {
  id: number;

  user_id: number;
  package_id: number;
  chat_id: number;

  invite_link: string;

  telegram_name: string | null;

  creates_join_request: boolean;

  is_retired: boolean;

  retired_reason: string | null;
  retired_at: string | null;

  last_used_at: string | null;

  created_by: number | null;

  source: string;

  created_at: string;
  updated_at: string;
};


export async function getPaymentPersonalLinks(
  userId: number,
  includeRetired = true
): Promise<
  ApiResponse<PersonalInviteLink[]>
> {
  const params =
    new URLSearchParams({
      include_retired:
        String(includeRetired),
    });

  const response = await fetch(
    `${API_BASE_URL}/payment/personal-links/users/${userId}?${params.toString()}`,
    {
      credentials: "include",
      cache: "no-store",
    }
  );

  if (!response.ok) {
    const error = (await response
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
