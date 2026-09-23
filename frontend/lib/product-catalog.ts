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
  price: number | null;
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

export type PublicProductSummary = {
  slug: string;
  name: string;
  description: string | null;
};

type ApiResponse<T> = {
  success: boolean;
  data: T;
  meta: Record<string, unknown>;
};

export class CatalogError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "CatalogError";
    this.status = status;
  }
}

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://localhost:8000/api/v1";

export async function getPaymentBotCatalog(): Promise<PublicProductCatalog> {
  return getProductCatalog("payment-bot");
}

export async function getProductCatalog(
  slug: string,
): Promise<PublicProductCatalog> {
  const response = await fetch(
    `${API_BASE_URL}/catalog/products/${encodeURIComponent(slug)}`,
  );

  if (!response.ok) {
    throw new CatalogError(
      response.status === 404
        ? "Produk tidak ditemukan."
        : "Gagal mengambil katalog produk.",
      response.status,
    );
  }

  const body: ApiResponse<PublicProductCatalog> =
    await response.json();

  return body.data;
}

export async function getProductList(): Promise<PublicProductSummary[]> {
  const response = await fetch(
    `${API_BASE_URL}/catalog/products`,
  );

  if (!response.ok) {
    throw new CatalogError(
      "Gagal mengambil daftar produk.",
      response.status,
    );
  }

  const body: ApiResponse<{ products: PublicProductSummary[] }> =
    await response.json();

  return body.data.products;
}