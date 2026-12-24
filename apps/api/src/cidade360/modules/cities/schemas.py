"""Contratos de entrada e saída para cidades brasileiras."""

from datetime import datetime
from typing import Literal
from typing import ClassVar
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CityCreate(BaseModel):
    """Dados mínimos para cadastrar um município no catálogo."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    VALID_STATE_CODES: ClassVar[frozenset[str]] = frozenset(
        {
            "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO",
            "MA", "MT", "MS", "MG", "PA", "PB", "PR", "PE", "PI",
            "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO",
        }
    )

    name: str = Field(min_length=2, max_length=120)
    state_code: str = Field(min_length=2, max_length=2)
    ibge_code: str | None = Field(default=None, pattern=r"^[0-9]{7}$")
    country_code: str = Field(default="BR", min_length=2, max_length=2)
    timezone: str = Field(default="America/Sao_Paulo", min_length=1, max_length=64)

    @field_validator("state_code", mode="before")
    @classmethod
    def normalize_state_code(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value

    @field_validator("state_code")
    @classmethod
    def validate_state_code(cls, value: str) -> str:
        if value not in cls.VALID_STATE_CODES:
            raise ValueError("Informe uma sigla válida de unidade federativa brasileira.")
        return value

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("Informe um identificador de fuso horário válido.") from exc
        return value

    @field_validator("country_code", mode="before")
    @classmethod
    def normalize_country_code(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value

    @field_validator("country_code")
    @classmethod
    def require_brazil_for_initial_release(cls, value: str) -> str:
        if value != "BR":
            raise ValueError("A primeira versão do catálogo atende municípios do Brasil.")
        return value


class CitySummary(BaseModel):
    """Representação pública e estável de um município."""

    model_config = ConfigDict(extra="forbid")

    id: UUID
    name: str
    state_code: str
    country_code: str = "BR"
    ibge_code: str | None = None


class CityProvenance(BaseModel):
    """Source metadata for an imported municipality, absent for older records."""
    city_id: UUID
    source_url: str | None
    payload_sha256: str | None
    record_count: int | None
    retrieved_at: datetime | None
    imported_at: datetime | None


class BoundaryProvenance(BaseModel):
    city_id: UUID
    status: Literal["UNKNOWN", "LEGACY", "IBGE_SIMPLIFIED"]
    ibge_code: str | None
    source_url: str | None
    source_version: str | None
    payload_sha256: str | None
    retrieved_at: datetime | None
    imported_at: datetime | None
