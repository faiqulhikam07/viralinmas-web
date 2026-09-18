const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://localhost:8000/api/v1";

type ApiResponse<T> = {
  success: boolean;
  data: T;
  meta: Record<string, unknown>;
};

export type ManageOffer = {
  id: number;
  slug: string;
  name: string;
  offer_type: "rental" | "source";
  duration_days: number | null;
  is_active: boolean;
};

export type ManageCapabilityRef = {
  id: number;
  key: string;
  name: string;
  category: string;
  availability: "available" | "planned" | "internal";
  is_customer_facing: boolean;
  is_active: boolean;
  enabled: boolean;
};

export type ManagePlan = {
  id: number;
  product_id: number;
  code: string;
  slug: string;
  name: string;
  description: string | null;
  sort_order: number;
  is_active: boolean;
  offers: ManageOffer[];
  capabilities: ManageCapabilityRef[];
};

export type ManageProduct = {
  id: number;
  slug: string;
  name: string;
  description: string | null;
  is_active: boolean;
  plans: ManagePlan[];
};

export type ManageCapability = {
  id: number;
  key: string;
  name: string;
  category: string;
  description: string | null;
  availability: "available" | "planned" | "internal";
  is_customer_facing: boolean;
  is_active: boolean;
};

export type LifecycleResult = {
  id: number;
  is_active: boolean;
  changed: boolean;
};

export type AssignmentResult = {
  assignment_id: number;
  plan_id: number;
  capability_id: number;
  enabled: boolean;
  changed: boolean;
};

async function manageRequest<T>(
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
    throw new Error(
      error?.detail ?? `Request failed (${response.status})`,
    );
  }

  return response.json();
}

export const listManageProducts = () =>
  manageRequest<ManageProduct[]>("/catalog/manage/products");

export const getManageProduct = (id: number) =>
  manageRequest<ManageProduct>(`/catalog/manage/products/${id}`);

export const createManageProduct = (payload: {
  slug: string;
  name: string;
  description?: string | null;
}) =>
  manageRequest<ManageProduct>("/catalog/manage/products", {
    method: "POST",
    body: JSON.stringify(payload),
  });

export const updateManageProduct = (
  id: number,
  payload: { name?: string; description?: string | null },
) =>
  manageRequest<ManageProduct>(`/catalog/manage/products/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });

export const changeProductLifecycle = (id: number, isActive: boolean) =>
  manageRequest<LifecycleResult>(
    `/catalog/manage/products/${id}/lifecycle`,
    {
      method: "POST",
      body: JSON.stringify({ is_active: isActive }),
    },
  );

export const listManagePlans = (productId: number) =>
  manageRequest<ManagePlan[]>(
    `/catalog/manage/products/${productId}/plans`,
  );

export const createManagePlan = (payload: {
  product_id: number;
  code: string;
  slug: string;
  name: string;
  description?: string | null;
  sort_order?: number;
}) =>
  manageRequest<ManagePlan>("/catalog/manage/plans", {
    method: "POST",
    body: JSON.stringify(payload),
  });

export const updateManagePlan = (
  id: number,
  payload: { name?: string; description?: string | null; sort_order?: number },
) =>
  manageRequest<ManagePlan>(`/catalog/manage/plans/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });

export const changePlanLifecycle = (id: number, isActive: boolean) =>
  manageRequest<LifecycleResult>(`/catalog/manage/plans/${id}/lifecycle`, {
    method: "POST",
    body: JSON.stringify({ is_active: isActive }),
  });

export const listManageCapabilities = () =>
  manageRequest<ManageCapability[]>("/catalog/manage/capabilities");

export const createManageCapability = (payload: {
  key: string;
  name: string;
  category: string;
  description?: string | null;
  availability?: "available" | "planned" | "internal";
  is_customer_facing?: boolean;
}) =>
  manageRequest<ManageCapability>("/catalog/manage/capabilities", {
    method: "POST",
    body: JSON.stringify(payload),
  });

export const updateManageCapability = (
  id: number,
  payload: {
    name?: string;
    category?: string;
    description?: string | null;
    availability?: "available" | "planned" | "internal";
    is_customer_facing?: boolean;
  },
) =>
  manageRequest<ManageCapability>(`/catalog/manage/capabilities/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });

export const changeCapabilityLifecycle = (id: number, isActive: boolean) =>
  manageRequest<LifecycleResult>(
    `/catalog/manage/capabilities/${id}/lifecycle`,
    {
      method: "POST",
      body: JSON.stringify({ is_active: isActive }),
    },
  );

export const assignCapabilityToPlan = (
  planId: number,
  payload: { capability_id: number; enabled?: boolean },
) =>
  manageRequest<AssignmentResult>(
    `/catalog/manage/plans/${planId}/capabilities`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
  );

export const changeCapabilityAssignment = (
  planId: number,
  capabilityId: number,
  enabled: boolean,
) =>
  manageRequest<AssignmentResult>(
    `/catalog/manage/plans/${planId}/capabilities/${capabilityId}`,
    {
      method: "PATCH",
      body: JSON.stringify({ enabled }),
    },
  );

export const listManageOffers = (planId: number) =>
  manageRequest<ManageOffer[]>(
    `/catalog/manage/plans/${planId}/offers`,
  );

export const createManageOffer = (payload: {
  plan_id: number;
  slug: string;
  name: string;
  offer_type: "rental" | "source";
  duration_days?: number | null;
}) =>
  manageRequest<ManageOffer>("/catalog/manage/offers", {
    method: "POST",
    body: JSON.stringify(payload),
  });

export const updateManageOffer = (
  id: number,
  payload: { name?: string; duration_days?: number | null },
) =>
  manageRequest<ManageOffer>(`/catalog/manage/offers/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });

export const changeOfferLifecycle = (id: number, isActive: boolean) =>
  manageRequest<LifecycleResult>(`/catalog/manage/offers/${id}/lifecycle`, {
    method: "POST",
    body: JSON.stringify({ is_active: isActive }),
  });
