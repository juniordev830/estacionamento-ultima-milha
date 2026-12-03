"""Aplicação HTTP inicial do Cidade 360."""

from fastapi import APIRouter, FastAPI
from pydantic import BaseModel

API_VERSION = "v1"
PRODUCT_VERSION = "0.1.0"


class HealthResponse(BaseModel):
    status: str
    service: str


class MetadataResponse(BaseModel):
    product: str
    version: str
    api_version: str


api_router = APIRouter(prefix=f"/api/{API_VERSION}")


@api_router.get("/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    """Confirma que o processo HTTP está ativo; não verifica dependências externas."""
    return HealthResponse(status="ok", service="cidade-360-api")


@api_router.get("/meta", response_model=MetadataResponse, tags=["system"])
def metadata() -> MetadataResponse:
    """Expõe metadados públicos da versão da API."""
    return MetadataResponse(
        product="Cidade 360",
        version=PRODUCT_VERSION,
        api_version=API_VERSION,
    )


app = FastAPI(
    title="Cidade 360 API",
    summary="API de inteligência urbana e descoberta de cidades.",
    description=(
        "API central do Cidade 360. A versão inicial disponibiliza endpoints "
        "de saúde e metadados enquanto os módulos de domínio são construídos."
    ),
    version=PRODUCT_VERSION,
    openapi_url=f"/api/{API_VERSION}/openapi.json",
    docs_url=f"/api/{API_VERSION}/docs",
    redoc_url=f"/api/{API_VERSION}/redoc",
)
app.include_router(api_router)
