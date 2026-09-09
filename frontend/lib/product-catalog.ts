export type CapabilityAvailability =
  | "available"
  | "planned"
  | "internal";

export type ProductOfferType =
  | "rental"
  | "source";

export type PublicCapability = {
  key: string;
  name: string;
  category: string;
  availability: CapabilityAvailability;
};

export type PublicProductOffer = {
  slug: string;
  name: string;
  offer_type: ProductOfferType;
  duration_days: number | null;
};

export type PublicProductPlan = {
  code: string;
  slug: string;
  name: string;
  description: string | null;
  capabilities: PublicCapability[];
  offers: PublicProductOffer[];
};

export type PublicProductCatalog = {
  slug: string;
  name: string;
  description: string | null;
  plans: PublicProductPlan[];
};

type ApiResponse<T> = {
  success: boolean;
  data: T;
  meta: Record<string, unknown>;
};

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://localhost:8000/api/v1";

export async function getPaymentBotCatalog(): Promise<PublicProductCatalog> {
  const response = await fetch(
    `${API_BASE_URL}/catalog/products/payment-bot`,
  );

  if (!response.ok) {
    throw new Error(
      "Gagal mengambil katalog Payment Bot.",
    );
  }

  const body: ApiResponse<PublicProductCatalog> =
    await response.json();

  return body.data;
}