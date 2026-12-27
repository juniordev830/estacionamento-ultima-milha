"""Aplicação HTTP inicial do Cidade 360."""

from datetime import datetime, timezone
import os
import re
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI, Path, Query, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from fastapi.exceptions import RequestValidationError
from psycopg import Error as DatabaseError
from pydantic import AfterValidator, AwareDatetime, BaseModel, BeforeValidator

from cidade360.modules.cities.repository import get_boundary_provenance, get_city, get_city_provenance, list_cities
from cidade360.modules.cities.schemas import BoundaryProvenance, CityCreate, CityProvenance, CitySummary
from cidade360.modules.places.repository import get_place, get_place_import_provenance, list_categories, list_places
from cidade360.modules.places.schemas import CategorySummary, PlaceSummary, PlaceImportProvenance

from cidade360.modules.pricing.repository import compare_prices, list_products, price_history, list_product_masters, compare_product_master
from cidade360.modules.pricing.schemas import PriceComparison, ProductSummary, ProductMaster
from cidade360.web_catalog import router as web_catalog_router

API_VERSION = "v1"
PRODUCT_VERSION = "0.1.0"
DEFAULT_CITY_PAGE_LIMIT = 50


def normalize_city_uf(value: str) -> str:
    return CityCreate.validate_state_code(value.upper())


def normalize_city_name_query(value: str) -> str:
    query = value.strip()
    if not query or "\0" in query:
        raise ValueError("Informe um trecho válido do nome do município.")
    return query


def require_iso_time(value: object) -> object:
    if not isinstance(value, str) or not re.search(r"(?:Z|[+-][0-9]{2}:[0-9]{2})$", value):
        raise ValueError("Informe instante ISO 8601 com fuso explícito.")
    return value


def normalize_utc(value: datetime) -> datetime:
    """Reject ranges that cannot be represented as UTC by the database client."""
    try:
        return value.astimezone(timezone.utc)
    except OverflowError as exc:
        raise ValueError("Instante fora do intervalo suportado em UTC.") from exc


ObservationTime = Annotated[AwareDatetime, BeforeValidator(require_iso_time), AfterValidator(normalize_utc)]


CityStateCode = Annotated[str, AfterValidator(normalize_city_uf)]
CityNameQuery = Annotated[str, AfterValidator(normalize_city_name_query)]


class HealthResponse(BaseModel):
    status: str
    service: str


class MetadataResponse(BaseModel):
    product: str
    version: str
    api_version: str


def validate_query_parameters(request: Request):
    """All v1 query parameters are named scalars on their own route."""
    seen = set()
    for name, _ in request.query_params.multi_items():
        if name in seen:
            # Neither user-controlled parameter names nor values belong in diagnostics.
            raise HTTPException(status_code=422, detail="Parâmetro de consulta repetido.",
                                headers={"Cache-Control": "no-store"})
        seen.add(name)
    if not seen:
        return
    # FastAPI builds these fields from the very endpoint signature it validates,
    # keeping the guard aligned with the documented scalar query contract. Path
    # parameters and router-level Request dependencies are not query fields.
    route = request.scope.get("route")
    if not isinstance(route, APIRoute) or seen.difference(
        field.alias for field in route.dependant.query_params
    ):
        raise HTTPException(status_code=422, detail="Parâmetro de consulta não reconhecido.",
                            headers={"Cache-Control": "no-store"})


api_router = APIRouter(prefix=f"/api/{API_VERSION}",
                      dependencies=[Depends(validate_query_parameters)])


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


def catalog_unavailable() -> JSONResponse:
    return JSONResponse(status_code=503, content={
        "error": {
            "code": "CITY_CATALOG_UNAVAILABLE",
            "message": "Catálogo de cidades indisponível.",
        }
    })


@api_router.get(
    "/ready", response_model=HealthResponse,
    responses={503: {"description": "Catálogo de cidades indisponível."}},
    tags=["system"],
)
def readiness() -> HealthResponse | JSONResponse:
    """Verifica a leitura do catálogo, sem retornar os registros."""
    dsn = os.environ.get("CIDADE360_DATABASE_DSN", "").strip()
    if not dsn:
        return catalog_unavailable()
    try:
        list_cities(dsn, limit=1, offset=0)
    except DatabaseError:
        return catalog_unavailable()
    return HealthResponse(status="ready", service="cidade-360-api")


@api_router.get(
    "/cities",
    response_model=list[CitySummary],
    responses={503: {"description": "Catálogo de cidades indisponível."}},
    tags=["cities"],
)
def cities(
    limit: Annotated[int | None, Query(ge=1, le=100, description="Máximo de cidades na página.")] = None,
    offset: Annotated[int | None, Query(ge=0, le=100_000, description="Número de cidades a pular.")] = None,
    state_code: Annotated[CityStateCode | None, Query(description="Sigla da UF, sem distinção de caixa.")] = None,
    q: Annotated[CityNameQuery | None, Query(max_length=100, description="Trecho literal do nome do município.")] = None,
    ibge_code: Annotated[str | None, Query(min_length=7, max_length=7, pattern=r"^[0-9]{7}$", description="Código IBGE exato, sete dígitos ASCII.")] = None,
) -> list[CitySummary] | JSONResponse:
    """Lista municípios, com paginação opcional e ordem determinística."""
    dsn = os.environ.get("CIDADE360_DATABASE_DSN", "").strip()
    if not dsn:
        return catalog_unavailable()
    try:
        page_limit = DEFAULT_CITY_PAGE_LIMIT if limit is None and offset is not None else limit
        filters = {}
        if state_code is not None:
            filters["state_code"] = state_code
        if q is not None:
            filters["name_query"] = q
        if ibge_code is not None:
            filters["ibge_code"] = ibge_code
        return list_cities(dsn, limit=page_limit, offset=offset or 0, **filters)
    except DatabaseError:
        return catalog_unavailable()


@api_router.get(
    "/cities/{cityId}",
    response_model=CitySummary,
    responses={
        404: {"description": "Cidade não encontrada."},
        503: {"description": "Catálogo de cidades indisponível."},
    },
    tags=["cities"],
)
def city_detail(city_id: Annotated[UUID, Path(alias="cityId")]) -> CitySummary | JSONResponse:
    """Consulta um município pelo UUID, sem acessar outros dados."""
    dsn = os.environ.get("CIDADE360_DATABASE_DSN", "").strip()
    if not dsn:
        return catalog_unavailable()
    try:
        city = get_city(dsn, city_id)
    except DatabaseError:
        return catalog_unavailable()
    if city is None:
        return JSONResponse(status_code=404, content={
            "error": {"code": "CITY_NOT_FOUND", "message": "Cidade não encontrada."}
        })
    return city


@api_router.get("/cities/{cityId}/provenance", response_model=CityProvenance, tags=["cities"])
def city_provenance(city_id: Annotated[UUID, Path(alias="cityId")]):
    """Snapshot origin; older municipalities explicitly return null provenance."""
    dsn = os.environ.get("CIDADE360_DATABASE_DSN", "").strip()
    if not dsn:
        return catalog_unavailable()
    try:
        result = get_city_provenance(dsn, city_id)
    except DatabaseError:
        return catalog_unavailable()
    if result is None:
        return JSONResponse(status_code=404, content={
            "error": {"code": "CITY_NOT_FOUND", "message": "Cidade não encontrada."}
        })
    return result


@api_router.get("/cities/{cityId}/boundary-provenance", response_model=BoundaryProvenance, tags=["cities"])
def boundary_provenance(city_id: Annotated[UUID, Path(alias="cityId")]):
    dsn = os.environ.get("CIDADE360_DATABASE_DSN", "").strip()
    if not dsn:
        return catalog_unavailable()
    try:
        result = get_boundary_provenance(dsn, city_id)
    except DatabaseError:
        return catalog_unavailable()
    if result is None:
        return JSONResponse(status_code=404, content={
            "error": {"code": "CITY_NOT_FOUND", "message": "Cidade não encontrada."}
        })
    return result


def place_catalog_unavailable() -> JSONResponse:
    return JSONResponse(status_code=503, content={
        "error": {"code": "PLACE_CATALOG_UNAVAILABLE", "message": "Catálogo de lugares indisponível."}
    })


@api_router.get("/categories", response_model=list[CategorySummary], tags=["places"])
def categories(limit: Annotated[int, Query(ge=1, le=100)] = 50,
               offset: Annotated[int, Query(ge=0, le=100_000)] = 0):
    dsn = os.environ.get("CIDADE360_DATABASE_DSN", "").strip()
    if not dsn:
        return place_catalog_unavailable()
    try:
        return list_categories(dsn, limit=limit, offset=offset)
    except DatabaseError:
        return place_catalog_unavailable()


@api_router.get("/places", response_model=list[PlaceSummary], tags=["places"])
def places(
    city_id: UUID,
    category_id: UUID | None = None,
    q: Annotated[CityNameQuery | None, Query(max_length=100)] = None,
    latitude: Annotated[float | None, Query(ge=-90, le=90, allow_inf_nan=False)] = None,
    longitude: Annotated[float | None, Query(ge=-180, le=180, allow_inf_nan=False)] = None,
    radius_m: Annotated[int | None, Query(ge=1, le=50_000)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
):
    if sum(value is not None for value in (latitude, longitude, radius_m)) not in (0, 3):
        raise HTTPException(status_code=422, detail="Informe latitude, longitude e radius_m em conjunto.")
    dsn = os.environ.get("CIDADE360_DATABASE_DSN", "").strip()
    if not dsn:
        return place_catalog_unavailable()
    try:
        return list_places(dsn, city_id=city_id, category_id=category_id, q=q,
                           latitude=latitude, longitude=longitude, radius_m=radius_m,
                           limit=limit, offset=offset)
    except DatabaseError:
        return place_catalog_unavailable()


@api_router.get("/places/{placeId}", response_model=PlaceSummary, tags=["places"])
def place_detail(place_id: Annotated[UUID, Path(alias="placeId")]):
    dsn = os.environ.get("CIDADE360_DATABASE_DSN", "").strip()
    if not dsn:
        return place_catalog_unavailable()
    try:
        result = get_place(dsn, place_id)
    except DatabaseError:
        return place_catalog_unavailable()
    if result is None:
        return JSONResponse(status_code=404, content={
            "error": {"code": "PLACE_NOT_FOUND", "message": "Lugar não encontrado."}
        })
    return result


@api_router.get("/places/{placeId}/import-provenance", response_model=PlaceImportProvenance, tags=["places"])
def place_import_provenance(place_id: Annotated[UUID, Path(alias="placeId")]):
    dsn = os.environ.get("CIDADE360_DATABASE_DSN", "").strip()
    if not dsn:
        return place_catalog_unavailable()
    try:
        result = get_place_import_provenance(dsn,place_id)
    except DatabaseError:
        return place_catalog_unavailable()
    if result is None:
        return JSONResponse(status_code=404, content={
            "error": {"code":"PLACE_NOT_FOUND", "message":"Lugar não encontrado."}
        })
    return result


@api_router.get("/prices/compare", response_model=list[PriceComparison], tags=["pricing"])
def prices_compare(
    city_id: UUID,
    item_key: Annotated[CityNameQuery, Query(max_length=180)],
    unit: Annotated[CityNameQuery, Query(max_length=40)],
    currency: Annotated[str, Query(pattern=r"^[A-Z]{3}$", min_length=3, max_length=3)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
):
    dsn = os.environ.get("CIDADE360_DATABASE_DSN", "").strip()
    try:
        if dsn:
            return compare_prices(dsn, city_id=city_id, item_key=item_key, unit=unit,
                                  currency=currency, limit=limit, offset=offset)
    except DatabaseError:
        pass
    return JSONResponse(status_code=503, content={
        "error": {"code": "PRICE_CATALOG_UNAVAILABLE", "message": "Catálogo de preços indisponível."}
    })


def price_catalog_unavailable():
    return JSONResponse(status_code=503, content={
        "error": {"code": "PRICE_CATALOG_UNAVAILABLE", "message": "Catálogo de preços indisponível."}
    })


@api_router.get("/products", response_model=list[ProductSummary], tags=["pricing"])
def products(
    city_id: UUID,
    q: Annotated[CityNameQuery | None, Query(max_length=180)] = None,
    unit: Annotated[CityNameQuery | None, Query(max_length=40)] = None,
    currency: Annotated[str | None, Query(pattern=r"^[A-Z]{3}$", min_length=3, max_length=3)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
):
    dsn = os.environ.get("CIDADE360_DATABASE_DSN", "").strip()
    try:
        if dsn:
            return list_products(dsn, city_id=city_id, q=q, unit=unit, currency=currency,
                                 limit=limit, offset=offset)
    except DatabaseError:
        pass
    return price_catalog_unavailable()


@api_router.get("/product-masters", response_model=list[ProductMaster], tags=["pricing"])
def product_masters(limit: Annotated[int, Query(ge=1, le=100)] = 50,
                    offset: Annotated[int, Query(ge=0, le=100_000)] = 0):
    dsn = os.environ.get("CIDADE360_DATABASE_DSN", "").strip()
    try:
        if dsn:
            return list_product_masters(dsn, limit=limit, offset=offset)
    except DatabaseError:
        pass
    return price_catalog_unavailable()


@api_router.get("/product-masters/{productId}/prices", response_model=list[PriceComparison], tags=["pricing"])
def master_prices(
    product_id: Annotated[UUID, Path(alias="productId")],
    city_id: UUID,
    currency: Annotated[str, Query(pattern=r"^[A-Z]{3}$", min_length=3, max_length=3)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
):
    dsn = os.environ.get("CIDADE360_DATABASE_DSN", "").strip()
    try:
        if dsn:
            return compare_product_master(dsn, product_id=product_id, city_id=city_id,
                                          currency=currency, limit=limit, offset=offset)
    except DatabaseError:
        pass
    return price_catalog_unavailable()


@api_router.get("/places/{placeId}/prices", response_model=list[PriceComparison], tags=["pricing"])
def place_prices(
    place_id: Annotated[UUID, Path(alias="placeId")],
    item_key: Annotated[CityNameQuery, Query(max_length=180)],
    unit: Annotated[CityNameQuery, Query(max_length=40)],
    currency: Annotated[str, Query(pattern=r"^[A-Z]{3}$", min_length=3, max_length=3)],
    observed_from: ObservationTime | None = None,
    observed_before: ObservationTime | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
):
    if observed_from is not None and observed_before is not None and observed_from >= observed_before:
        raise HTTPException(status_code=422, detail="O início deve anteceder o fim do período.")
    dsn = os.environ.get("CIDADE360_DATABASE_DSN", "").strip()
    try:
        if dsn:
            return price_history(dsn, place_id=place_id, item_key=item_key, unit=unit,
                                 currency=currency, observed_from=observed_from,
                                 observed_before=observed_before, limit=limit, offset=offset)
    except DatabaseError:
        pass
    return price_catalog_unavailable()


app = FastAPI(
    title="Cidade 360 API",
    summary="API de inteligência urbana e descoberta de cidades.",
    description=(
        "API central do Cidade 360: saúde, metadados, cidades, categorias, lugares e preços observados."
    ),
    version=PRODUCT_VERSION,
    openapi_url=f"/api/{API_VERSION}/openapi.json",
    docs_url=f"/api/{API_VERSION}/docs",
    redoc_url=f"/api/{API_VERSION}/redoc",
)
@app.exception_handler(RequestValidationError)
async def private_validation_errors(_request: Request, exc: RequestValidationError):
    # Validation of public query/path parameters must not reflect personal
    # coordinates, search text or malformed identifiers into error bodies.
    # Preserve the standard detail/loc/type shape without input, context or
    # exception text (which may itself include the rejected value).
    return JSONResponse(
        status_code=422,
        content={"detail": [
            {"loc": list(error["loc"]), "type": error["type"], "msg": "Entrada inválida."}
            for error in exc.errors()
        ]},
        headers={"Cache-Control": "no-store"},
    )


@app.middleware("http")
async def do_not_cache_places(request: Request, call_next):
    response = await call_next(request)
    if (request.url.path.rstrip("/") == f"/api/{API_VERSION}/places"
            or request.url.path.startswith(f"/api/{API_VERSION}/places/")
            or request.url.path.startswith(f"/api/{API_VERSION}/product-masters")
            or request.url.path.rstrip("/") in (f"/api/{API_VERSION}/prices/compare",
                                               f"/api/{API_VERSION}/products")):
        response.headers["Cache-Control"] = "no-store"
    return response


app.include_router(api_router)

app.include_router(web_catalog_router)
