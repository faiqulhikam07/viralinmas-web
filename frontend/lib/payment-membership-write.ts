import {
  API_BASE_URL,
  ApiResponse,
} from "@/lib/api";


export type MembershipRevokeResult = {
  user_id: number;
  package_id: number;

  package_name: string | null;

  entitlement_ids: number[];
  entitlements_revoked: number;

  member_link_ids: number[];
  member_links_deactivated: number;

  telegram_action_performed: boolean;

  message: string;
};


export type MembershipRevokePayload = {
  confirmation: "REVOKE";
  reason: string;
  ownerPassword: string;
};


export async function revokePaymentMembership(
  userId: number,
  packageId: number,
  payload: MembershipRevokePayload
): Promise<
  ApiResponse<MembershipRevokeResult>
> {
  const response = await fetch(
    `${API_BASE_URL}/payment/memberships/${userId}/packages/${packageId}/revoke`,
    {
      method: "POST",

      credentials: "include",

      cache: "no-store",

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