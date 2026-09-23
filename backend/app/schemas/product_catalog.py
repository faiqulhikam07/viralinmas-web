from pydantic import BaseModel

from app.models import CapabilityAvailability, ProductOfferType


class PublicCapabilityData(BaseModel):
    key: str
    name: str
    category: str
    availability: CapabilityAvailability


class PublicProductOfferData(BaseModel):
    slug: str
    name: str
    offer_type: ProductOfferType
    duration_days: int | None
    price: int | None


class PublicProductPlanData(BaseModel):
    code: str
    slug: str
    name: str
    description: str | None
    capabilities: list[PublicCapabilityData]
    offers: list[PublicProductOfferData]


class PublicProductCatalogData(BaseModel):
    slug: str
    name: str
    description: str | None
    plans: list[PublicProductPlanData]


class PublicProductSummary(BaseModel):
    slug: str
    name: str
    description: str | None


class PublicProductListData(BaseModel):
    products: list[PublicProductSummary]