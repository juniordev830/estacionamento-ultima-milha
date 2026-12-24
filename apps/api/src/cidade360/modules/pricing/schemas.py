"""Contratos de observações de preços com proveniência."""

from datetime import datetime
from decimal import Decimal
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


from cidade360.modules.places.schemas import SourceSummary


class PriceSourceType(str, Enum):
    PUBLIC = "PUBLIC"
    PARTNER = "PARTNER"
    BUSINESS = "BUSINESS"
    COMMUNITY = "COMMUNITY"
    PROVIDER = "PROVIDER"
    MANUAL = "MANUAL"
    ESTIMATED = "ESTIMATED"


class PriceVerificationStatus(str, Enum):
    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"
    STALE = "STALE"


class PriceObservationCreate(BaseModel):
    """Preço observado; nunca representa automaticamente um preço atual."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    place_id: UUID
    source_id: UUID
    item_name: str = Field(min_length=2, max_length=180)
    amount: Decimal = Field(gt=Decimal("0"), max_digits=12, decimal_places=2)
    currency: str = Field(default="BRL", min_length=3, max_length=3)
    unit: str = Field(min_length=1, max_length=40)
    observed_at: datetime
    valid_until: datetime | None = None

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value

    @field_validator("currency")
    @classmethod
    def validate_currency_code(cls, value: str) -> str:
        if not value.isalpha() or not value.isascii():
            raise ValueError("A moeda deve usar um código alfabético de três letras.")
        return value

    @field_validator("observed_at", "valid_until")
    @classmethod
    def require_timezone_aware_datetime(cls, value: datetime | None) -> datetime | None:
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("A data precisa incluir fuso horário.")
        return value

    @model_validator(mode="after")
    def valid_until_must_follow_observation(self) -> "PriceObservationCreate":
        if self.valid_until is not None and self.valid_until <= self.observed_at:
            raise ValueError("A validade deve ser posterior à data de observação.")
        return self


class PriceObservationRead(BaseModel):
    """Preço publicado com classificação de origem e verificação do servidor."""

    model_config = ConfigDict(extra="forbid")

    id: UUID
    place_id: UUID
    source_id: UUID
    item_name: str
    amount: Decimal
    currency: str
    unit: str
    source_type: PriceSourceType
    verification_status: PriceVerificationStatus
    observed_at: datetime
    valid_until: datetime | None = None


class PriceComparison(PriceObservationRead):
    """One comparable observation; provenance is never omitted."""

    place_name: str
    normalized_item_key: str
    source: SourceSummary


class ProductSummary(BaseModel):
    """Selectable observation group, not a canonical product registration."""

    normalized_item_key: str
    item_name: str
    currency: str
    unit: str


class ProductMaster(BaseModel):
    """Independently reviewed canonical definition; no inferred equivalence."""

    id: UUID
    product_key: str
    category_id: UUID
    name: str
    variant: str
    unit: str
