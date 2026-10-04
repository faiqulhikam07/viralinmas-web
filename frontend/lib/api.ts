export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://localhost:8000/api/v1";

export type ApiResponse<T> = {
  success: boolean;
  data: T;
  meta: Record<string, unknown>;
};

export type AdminPermissionValue =
  | "audit.read"
  | "bots.read"
  | "customers.read"
  | "dashboard.read"
  | "analytics.read"
  | "operations.read"
  | "payment.read"
  | "commerce.read"
  | "catalog.read"
  | "bot_definitions.read"
  | "bot_instances.read"
  | "support.read"
  | "transactions.read";

export type AuthUser = {
  id: number;
  username: string;
  role: "OWNER" | "ADMIN";
  permissions: AdminPermissionValue[];
  email?: string | null;
  email_verified?: boolean;
};

export type HealthData = {
  app: string;
  environment: string;
  status: "ok" | "degraded";
  database: {
    status: "ok" | "error";
    message?: string | null;
  };
};

export type HealthResponse =
  ApiResponse<HealthData>;

export type DashboardSummary = {
  bots: {
    total: number;
    online: number;
    offline: number;
    degraded: number;
    unknown: number;
    active: number;
    inactive: number;
  };
  admins_total: number;
  admins_active: number;
  sessions_active: number;
  audit_logs_total: number;
};

export type BotData = {
  id: number;
  bot_key: string;
  name: string;
  bot_type: "payment" | "media";
  telegram_bot_id: string | null;
  username: string | null;
  status:
    | "unknown"
    | "online"
    | "offline"
    | "degraded";
  is_active: boolean;
  last_seen_at: string | null;
  created_at: string;
  updated_at: string;
};

export type BotUpdate = {
  name?: string;
  telegram_bot_id?: string | null;
  username?: string | null;
  is_active?: boolean;
  owner_password: string;
};

export type AuditLog = {
  id: number;
  admin_user_id: number | null;
  action: string;
  resource_type: string | null;
  resource_id: string | null;
  description: string | null;
  created_at: string;
};

export type AdminData = {
  id: number;
  username: string;
  role: "OWNER" | "ADMIN";
  is_active: boolean;
  admin_status?: "PENDING" | "INVITED" | "ACTIVE";
  email?: string | null;
  email_verified?: boolean;
  created_at: string;
};

export type PaymentSummary = {
  users_total: number;
  transactions_total: number;
  transactions_pending: number;
  transactions_processing: number;
  transactions_approved: number;
  revenue_approved: number;
  packages_total: number;
  packages_visible: number;
  entitlements_active: number;
  member_links_active: number;
  manual_claims_pending: number;
};

export type PaymentTransaction = {
  id: number;
  user_id: number | null;
  package_type: string | null;
  package_label: string | null;
  harga_bayar: number | null;
  promo_used: string | null;
  status: string | null;
  created_at: string | null;
  transaction_code: string | null;
  source: string | null;
  created_by: number | null;
};

export type TransactionItem = {
  id: number;
  transaction_code: string;
  package_id: number;
  package_name_snapshot: string;
  package_price_snapshot: number | null;
  created_at: string | null;
};

export type PaymentTransactionDetail =
  PaymentTransaction & {
    items: TransactionItem[];
  };

export type PaymentUser = {
  user_id: number;
  first_name: string | null;
  username: string | null;
  join_date: string | null;
  last_active: string | null;
};

export type VipPackage = {
  id: number;
  nama: string | null;
  harga: number | null;
  duration_days: number | null;
  group_id: number | null;
  banner_file_id: string | null;
  caption: string | null;
  is_visible: number | null;
};

export type VipPackageManage =
  VipPackage & {
    link: string | null;
  };

export type VipPackageUsage = {
  package_id: number;

  entitlements_total: number;
  entitlements_active: number;

  member_links_total: number;
  member_links_active: number;

  transaction_items_total: number;

  has_dependencies: boolean;

  legacy_transaction_note: string;
};

export type VipPackageCreate = {
  nama: string;
  harga: number;
  duration_days?: number | null;
  group_id?: number | null;
  link?: string | null;
  banner_file_id?: string | null;
  caption?: string | null;
  is_visible?: 0 | 1;
};

export type VipPackageLifecycle = {
  id: number;
  retired: boolean;
  is_visible: number | null;
  changed: boolean;
};

export type VipPackageDeleteResult = {
  deleted: boolean;
  id: number;
};

export type VipPackageUpdate = {
  nama?: string;
  harga?: number;
  duration_days?: number | null;
  group_id?: number | null;
  link?: string | null;
  banner_file_id?: string | null;
  caption?: string | null;
  is_visible?: 0 | 1;
};

export type VipEntitlement = {
  id: number;
  user_id: number;
  package_id: number;
  source: string;
  source_ref: string | null;
  status: string;
  approved_by: number | null;
  note: string | null;
  expires_at: string | null;
  is_active: boolean;
  is_expired: boolean;
  created_at: string | null;
  updated_at: string | null;
};

export type MemberLink = {
  id: number;
  user_id: number | null;
  username: string | null;
  chat_id: number | null;
  group_name: string | null;
  status: string | null;
  promo: string | null;
  join_date: string | null;
  transaction_code: string | null;
  package_id: number | null;
};

export type ManualClaim = {
  claim_code: string;
  package_id: number;
  package_name_snapshot: string;
  amount: number;
  owner_id: number;
  customer_note: string | null;
  status: string;
  claimed_user_id: number | null;
  transaction_code: string | null;
  created_at: string | null;
  updated_at: string | null;
};

export type MembershipEntitlement = {
  id: number;
  package_id: number;
  package_name: string | null;

  source: string;
  source_ref: string | null;
  status: string;

  expires_at: string | null;
  is_active: boolean;
  is_expired: boolean;

  approved_by: number | null;
  note: string | null;

  created_at: string | null;
  updated_at: string | null;
};

export type MembershipLink = {
  id: number;

  package_id: number | null;
  package_name: string | null;

  group_name: string | null;
  chat_id: number | null;

  status: string | null;
  promo: string | null;

  transaction_code: string | null;
  join_date: string | null;
};

export type MembershipUser = {
  user_id: number;

  user_exists: boolean;

  first_name: string | null;
  username: string | null;

  join_date: string | null;
  last_active: string | null;
};

export type PaymentMembership = {
  user: MembershipUser;

  entitlements_total: number;
  entitlements_active: number;

  member_links_total: number;
  member_links_active: number;

  package_ids: number[];

  entitlements: MembershipEntitlement[];
  member_links: MembershipLink[];
};

export type PaymentMembershipSummary = {
  active_entitlements: number;
  active_member_links: number;

  entitlement_users: number;
  orphan_entitlement_users: number;

  note: string;
};

export type MembershipRevokePreview = {
  user_id: number;
  package_id: number;

  package_name: string | null;
  package_group_id: number | null;

  user_exists: boolean;

  active_entitlement_ids: number[];
  active_entitlements_count: number;

  active_member_link_ids: number[];
  active_member_links_count: number;

  can_revoke: boolean;

  warning: string;
};

export type RevenueDataPoint = {
  date: string;
  revenue: number;
  transaction_count: number;
};

export type PackagePerformance = {
  package_id: number;
  package_name: string;
  total_revenue: number;
  transaction_count: number;
  percentage: number;
};

export type RetentionData = {
  period: string;
  new_users: number;
  returning_users: number;
  churned_users: number;
  retention_rate: number;
};

export type TransactionStatusSummary = {
  status: string;
  count: number;
  total_revenue: number;
};

export type AnalyticsSummary = {
  total_revenue: number;
  total_transactions: number;
  active_members: number;
  average_transaction_value: number;
  revenue_today: number;
  revenue_this_month: number;
};

export type RevenueChartResponse = {
  period: string;
  data: RevenueDataPoint[];
};

export type PackagePerformanceResponse = {
  data: PackagePerformance[];
};

export type RetentionResponse = {
  data: RetentionData[];
};

export type TransactionStatusResponse = {
  data: TransactionStatusSummary[];
};

export type AnalyticsOverviewResponse = {
  summary: AnalyticsSummary;
  revenue_chart: RevenueChartResponse;
  package_performance: PackagePerformanceResponse;
  retention: RetentionResponse;
  transaction_status: TransactionStatusResponse;
};

export type TransactionQuery = {
  page?: number;
  limit?: number;
  status?: string;
  userId?: number;
  source?: string;
  q?: string;
};

export type UserQuery = {
  page?: number;
  limit?: number;
  q?: string;
};

export type EntitlementQuery = {
  page?: number;
  limit?: number;
  status?: string;
  userId?: number;
  packageId?: number;
};

export type MemberLinkQuery = {
  page?: number;
  limit?: number;
  status?: string;
  userId?: number;
  packageId?: number;
  q?: string;
};

export type ManualClaimQuery = {
  page?: number;
  limit?: number;
  status?: string;
  q?: string;
};

function buildQuery(
  values: Record<
    string,
    | string
    | number
    | boolean
    | undefined
    | null
  >
) {
  const params =
    new URLSearchParams();

  Object.entries(values).forEach(
    ([key, value]) => {
      if (
        value !== undefined &&
        value !== null &&
        value !== ""
      ) {
        params.set(
          key,
          String(value)
        );
      }
    }
  );

  const query =
    params.toString();

  return query
    ? `?${query}`
    : "";
}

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

export const login = (
  username: string,
  password: string
) =>
  request<{
    user: AuthUser;
    expires_at: string;
  }>("/auth/login", {
    method: "POST",
    headers: {
      "Content-Type":
        "application/json",
    },
    body: JSON.stringify({
      username,
      password,
    }),
  });

export const logout = () =>
  request<{ message: string }>(
    "/auth/logout",
    {
      method: "POST",
    }
  );

export const getMe = () =>
  request<AuthUser>(
    "/auth/me"
  );

export type AdminSessionInfo = {
  id: number;
  ip_address: string | null;
  user_agent: string | null;
  expires_at: string;
  last_seen_at: string | null;
  revoked_at: string | null;
  created_at: string;
  is_current: boolean;
};

export type AdminSessionsData = {
  sessions: AdminSessionInfo[];
  current_session_id: number | null;
};

export const getMySessions = () =>
  request<AdminSessionsData>(
    "/auth/sessions"
  );

export const revokeMySession = (
  sessionId: number
) =>
  request<{ message: string }>(
    "/auth/sessions/revoke",
    {
      method: "POST",
      headers: {
        "Content-Type":
          "application/json",
      },
      body: JSON.stringify({
        session_id: sessionId,
      }),
    }
  );

export const revokeAllOtherSessions = () =>
  request<{
    message: string;
    revoked_count: number;
  }>("/auth/sessions/revoke-all-others", {
    method: "POST",
  });

export const getHealth = (
  signal?: AbortSignal
) =>
  request<HealthData>(
    "/health",
    {
      signal,
    }
  );

export const getDashboard = () =>
  request<DashboardSummary>(
    "/dashboard/summary"
  );

export const getBots = () =>
  request<BotData[]>(
    "/bots"
  );

export const updateBot = (
  botId: number,
  payload: BotUpdate
) =>
  request<BotData>(
    `/bots/${botId}`,
    {
      method: "PATCH",
      headers: {
        "Content-Type":
          "application/json",
      },
      body: JSON.stringify(
        payload
      ),
    }
  );

export const getAuditLogs = (
  userId?: number
) =>
  request<AuditLog[]>(
    `/audit-logs${buildQuery({
      user_id: userId,
      limit: 50,
    })}`
  );

export const getAdmins = () =>
  request<AdminData[]>(
    "/admins"
  );

export const createAdmin = (
  username: string,
  password: string
) =>
  request<AdminData>(
    "/admins",
    {
      method: "POST",
      headers: {
        "Content-Type":
          "application/json",
      },
      body: JSON.stringify({
        username,
        password,
      }),
    }
  );

export const updateAdminStatus = (
  adminId: number,
  isActive: boolean
) =>
  request<AdminData>(
    `/admins/${adminId}`,
    {
      method: "PATCH",
      headers: {
        "Content-Type":
          "application/json",
      },
      body: JSON.stringify({
        is_active:
          isActive,
      }),
    }
  );

export const getPaymentSummary = () =>
  request<PaymentSummary>(
    "/payment/summary"
  );

export const getPaymentTransactions = (
  query: TransactionQuery = {}
) =>
  request<PaymentTransaction[]>(
    `/payment/transactions${buildQuery({
      page: query.page ?? 1,
      limit: query.limit ?? 20,
      status: query.status,
      user_id: query.userId,
      source: query.source,
      q: query.q,
    })}`
  );

export const getPaymentTransaction = (
  transactionId: number
) =>
  request<PaymentTransactionDetail>(
    `/payment/transactions/${transactionId}`
  );

export const getPaymentUsers = (
  query: UserQuery = {}
) =>
  request<PaymentUser[]>(
    `/payment/users${buildQuery({
      page: query.page ?? 1,
      limit: query.limit ?? 20,
      q: query.q,
    })}`
  );

export const getPaymentUser = (
  userId: number
) =>
  request<PaymentUser>(
    `/payment/users/${userId}`
  );

export const getPaymentPackages = (
  visible?: boolean
) =>
  request<VipPackage[]>(
    `/payment/packages${buildQuery({
      visible,
    })}`
  );

export const getPaymentPackage = (
  packageId: number
) =>
  request<VipPackage>(
    `/payment/packages/${packageId}`
  );

export const getPaymentPackageManage = (
  packageId: number
) =>
  request<VipPackageManage>(
    `/payment/packages/${packageId}/manage`
  );

export const getPaymentPackageUsage = (
  packageId: number
) =>
  request<VipPackageUsage>(
    `/payment/packages/${packageId}/usage`
  );

export const createPaymentPackage = (
  payload: VipPackageCreate
) =>
  request<VipPackageManage>(
    "/payment/packages",
    {
      method: "POST",
      headers: {
        "Content-Type":
          "application/json",
      },
      body: JSON.stringify(
        payload
      ),
    }
  );

/** Covered high-risk package mutations: a fresh OWNER password is mandatory. */
export type VipPackageUpdateInput = VipPackageUpdate & {
  owner_password: string;
};

export type VipPackageLifecycleInput = {
  retired: boolean;
  reason: string;
  owner_password: string;
};

export type VipPackageDeleteInput = {
  reason: string;
  owner_password: string;
};

export const updatePaymentPackage = (
  packageId: number,
  payload: VipPackageUpdateInput
) =>
  request<VipPackageManage>(
    `/payment/packages/${packageId}`,
    {
      method: "PATCH",
      headers: {
        "Content-Type":
          "application/json",
      },
      body: JSON.stringify(
        payload
      ),
    }
  );

export const changePaymentPackageLifecycle = (
  packageId: number,
  payload: VipPackageLifecycleInput
) =>
  request<VipPackageLifecycle>(
    `/payment/packages/${packageId}/lifecycle`,
    {
      method: "POST",
      headers: {
        "Content-Type":
          "application/json",
      },
      body: JSON.stringify({
        ...payload,
        confirmation: "RETIRE",
      }),
    }
  );

export const deletePaymentPackage = (
  packageId: number,
  input: VipPackageDeleteInput
) =>
  request<VipPackageDeleteResult>(
    `/payment/packages/${packageId}`,
    {
      method: "DELETE",
      headers: {
        "Content-Type":
          "application/json",
      },
      body: JSON.stringify({
        ...input,
        confirmation: "HAPUS",
      }),
    }
  );

export const getPaymentEntitlements = (
  query: EntitlementQuery = {}
) =>
  request<VipEntitlement[]>(
    `/payment/entitlements${buildQuery({
      page: query.page ?? 1,
      limit: query.limit ?? 20,
      status: query.status,
      user_id: query.userId,
      package_id:
        query.packageId,
    })}`
  );

export const getPaymentMemberLinks = (
  query: MemberLinkQuery = {}
) =>
  request<MemberLink[]>(
    `/payment/member-links${buildQuery({
      page: query.page ?? 1,
      limit: query.limit ?? 20,
      status: query.status,
      user_id: query.userId,
      package_id:
        query.packageId,
      q: query.q,
    })}`
  );

export const getPaymentManualClaims = (
  query: ManualClaimQuery = {}
) =>
  request<ManualClaim[]>(
    `/payment/manual-claims${buildQuery({
      page: query.page ?? 1,
      limit: query.limit ?? 20,
      status: query.status,
      q: query.q,
    })}`
  );

export const getPaymentManualClaim = (
  claimCode: string
) =>
  request<ManualClaim>(
    `/payment/manual-claims/${encodeURIComponent(
      claimCode
    )}`
  );

export const getPaymentMembershipSummary =
  () =>
    request<PaymentMembershipSummary>(
      "/payment/memberships/summary"
    );

export const getPaymentMembership = (
  userId: number
) =>
  request<PaymentMembership>(
    `/payment/memberships/${userId}`
  );

export const getMembershipRevokePreview = (
  userId: number,
  packageId: number
) =>
  request<MembershipRevokePreview>(
    `/payment/memberships/${userId}/packages/${packageId}/revoke-preview`
  );

export const getAnalyticsOverview = (
  period: string = "monthly"
) =>
  request<AnalyticsOverviewResponse>(
    `/analytics/overview${buildQuery({
      period,
    })}`
  );