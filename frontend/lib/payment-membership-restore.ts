import {
  API_BASE_URL,
  ApiResponse,
} from "@/lib/api";


export type MembershipRestorePreview = {
  user_id: number;
  package_id: number;

  package_name: string | null;
  package_group_id: number | null;

  user_exists: boolean;

  revoked_entitlement_ids: number[];
  revoked_entitlements_count: number;

  expired_entitlement_ids: number[];
  expired_entitlements_count: number;

  inactive_member_link_ids: number[];
  inactive_member_links_count: number;

  has_active_entitlement: boolean;
  has_active_member_link: boolean;

  conflict_member_link_ids: number[];

  can_restore: boolean;

  warning: string;
};


export type MembershipRestoreResult = {
  user_id: number;
  package_id: number;

  package_name: string | null;

  entitlement_ids: number[];
  entitlements_restored: number;

  member_link_ids: number[];
  member_links_restored: number;

  telegram_action_performed: boolean;

  message: string;
};


export type MembershipRestorePayload = {
  confirmation: "RESTORE";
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


export function getMembershipRestorePreview(
  userId: number,
  packageId: number
) {
  return request<MembershipRestorePreview>(
    `/payment/memberships/${userId}/packages/${packageId}/restore-preview`
  );
}


export function restorePaymentMembership(
  userId: number,
  packageId: number,
  payload: MembershipRestorePayload
) {
  return request<MembershipRestoreResult>(
    `/payment/memberships/${userId}/packages/${packageId}/restore`,
    {
      method: "POST",

      headers: {
        "Content-Type":
          "application/json",
      },

      body: JSON.stringify({
        confirmation: payload.confirmation,
        reason: payload.reason,
        owner_password: payload.ownerPassword,
      }),
    }
  );
}