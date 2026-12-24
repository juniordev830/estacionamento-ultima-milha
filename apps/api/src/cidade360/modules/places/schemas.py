"""Contratos de estabelecimentos e pontos de interesse."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class PlaceCreate(BaseModel):
    """Dados validados para cadastrar um ponto de interesse."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    city_id: UUID
    category_id: UUID
    name: str = Field(min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    address: str | None = Field(default=None, max_length=500)
    neighborhood: str | None = Field(default=None, max_length=120)
    latitude: float = Field(ge=-90, le=90, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, allow_inf_nan=False)
    source_id: UUID | None = None

    @field_validator("name")
    @classmethod
    def require_non_blank_name(cls, value: str) -> str:
        if not value:
            raise ValueError("O nome do estabelecimento não pode ficar vazio.")
        return value


class CategorySummary(BaseModel):
    id: UUID
    parent_id: UUID | None
    slug: str
    name: str
    description: str | None


class SourceSummary(BaseModel):
    id: UUID
    name: str
    source_type: str
    attribution: str | None
    license_url: str | None
    terms_url: str | None


class PlaceSummary(BaseModel):
    id: UUID
    city_id: UUID
    category_id: UUID
    name: str
    address: str | None
    latitude: float
    longitude: float
    distance_m: float | None
    last_verified_at: datetime | None
    updated_at: datetime
    source: SourceSummary


class PlaceImportProvenance(BaseModel):
    place_id: UUID
    dataset_url: str | None
    dataset_version: str | None
    license_url: str | None
    attribution: str | None
    upstream_sha256: str | None
    payload_sha256: str | None
    retrieved_at: datetime | None
    imported_at: datetime | None
