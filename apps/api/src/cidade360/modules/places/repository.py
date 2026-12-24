"""Lean public read projection; no provider identifiers or private metadata."""
from uuid import UUID

from psycopg import sql

from cidade360.modules.cities.repository import _readonly_connection
from .schemas import CategorySummary, PlaceSummary, PlaceImportProvenance


def list_categories(dsn: str, *, limit: int, offset: int) -> list[CategorySummary]:
    with _readonly_connection(dsn) as connection:
        rows = connection.execute("""
            SELECT id, parent_id, slug, name, description FROM public.categories
            WHERE is_active ORDER BY name COLLATE "C", id LIMIT %s OFFSET %s
        """, (limit, offset)).fetchall()
    return [CategorySummary.model_validate(row) for row in rows]


def list_places(dsn: str, *, city_id: UUID, category_id: UUID | None = None,
                q: str | None = None, latitude: float | None = None,
                longitude: float | None = None, radius_m: int | None = None,
                limit: int = 50, offset: int = 0) -> list[PlaceSummary]:
    conditions = [sql.SQL("p.city_id = %s"), sql.SQL("p.status = 'ACTIVE'"),
                  sql.SQL("c.is_active"), sql.SQL("s.is_active")]
    filters = [city_id]
    prefix = sql.SQL("")
    params = []
    point_join = sql.SQL("")
    distance = sql.SQL("NULL::double precision")
    order = sql.SQL('p.name COLLATE "C", p.id')
    if latitude is not None:
        prefix = sql.SQL("WITH origin AS (SELECT ST_SetSRID(ST_MakePoint(%s, %s),4326)::geography AS point)")
        params.extend((longitude, latitude))
        point_join = sql.SQL("CROSS JOIN origin")
        distance = sql.SQL("ST_Distance(p.location, origin.point)")
        conditions.append(sql.SQL("ST_DWithin(p.location, origin.point, %s)"))
        filters.append(radius_m)
        order = sql.SQL('distance_m, p.name COLLATE "C", p.id')
    if category_id is not None:
        conditions.append(sql.SQL("p.category_id = %s"))
        filters.append(category_id)
    if q is not None:
        conditions.append(sql.SQL("strpos(lower(p.name), lower(%s)) > 0"))
        filters.append(q)
    statement = sql.SQL("""
        {prefix}
        SELECT p.id, p.city_id, p.category_id, p.name, p.address,
               ST_Y(p.location::geometry) AS latitude,
               ST_X(p.location::geometry) AS longitude,
               {distance} AS distance_m, p.last_verified_at, p.updated_at,
               jsonb_build_object('id',s.id,'name',s.name,'source_type',s.source_type,
                   'attribution',s.attribution,'license_url',s.license_url,'terms_url',s.terms_url) AS source
        FROM public.places p
        JOIN public.categories c ON c.id=p.category_id
        JOIN public.data_sources s ON s.id=p.source_id
        {point_join}
        WHERE {conditions}
        ORDER BY {order} LIMIT %s OFFSET %s
    """).format(prefix=prefix, distance=distance, point_join=point_join,
                conditions=sql.SQL(" AND ").join(conditions), order=order)
    with _readonly_connection(dsn) as connection:
        rows = connection.execute(statement, params + filters + [limit, offset]).fetchall()
    return [PlaceSummary.model_validate(row) for row in rows]


def get_place(dsn: str, place_id: UUID) -> PlaceSummary | None:
    with _readonly_connection(dsn) as connection:
        row = connection.execute("""
            SELECT p.id, p.city_id, p.category_id, p.name, p.address,
                   ST_Y(p.location::geometry) AS latitude,
                   ST_X(p.location::geometry) AS longitude,
                   NULL::double precision AS distance_m, p.last_verified_at, p.updated_at,
                   jsonb_build_object('id',s.id,'name',s.name,'source_type',s.source_type,
                    'attribution',s.attribution,'license_url',s.license_url,'terms_url',s.terms_url) AS source
            FROM public.places p
            JOIN public.categories c ON c.id=p.category_id
            JOIN public.data_sources s ON s.id=p.source_id
            WHERE p.id=%s AND p.status='ACTIVE' AND c.is_active AND s.is_active
        """, (place_id,)).fetchone()
    return None if row is None else PlaceSummary.model_validate(row)

def get_place_import_provenance(dsn: str, place_id: UUID) -> PlaceImportProvenance | None:
    with _readonly_connection(dsn) as connection:
        row = connection.execute("""
            SELECT p.id AS place_id,i.dataset_url,i.dataset_version,i.license_url,i.attribution,
                   i.upstream_sha256,i.payload_sha256,i.retrieved_at,i.imported_at
            FROM public.places p
            JOIN public.categories c ON c.id=p.category_id AND c.is_active
            JOIN public.data_sources s ON s.id=p.source_id AND s.is_active
            LEFT JOIN public.public_place_imports i ON i.place_id=p.id AND i.source_id=p.source_id
            WHERE p.id=%s AND p.status='ACTIVE'
        """,(place_id,)).fetchone()
    return None if row is None else PlaceImportProvenance.model_validate(row)
