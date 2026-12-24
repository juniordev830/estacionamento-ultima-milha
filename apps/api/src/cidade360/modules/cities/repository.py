"""Read the public CitySummary fields from the local catalog."""

from contextlib import contextmanager
from uuid import UUID

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

from .schemas import BoundaryProvenance, CityProvenance, CitySummary


@contextmanager
def _readonly_connection(dsn: str):
    with psycopg.connect(
        dsn,
        connect_timeout=3,
        options="-c statement_timeout=3000",
        row_factory=dict_row,
    ) as connection:
        connection.read_only = True
        yield connection


def list_cities(
    dsn: str, *, limit: int | None = None, offset: int = 0,
    state_code: str | None = None, name_query: str | None = None,
    ibge_code: str | None = None,
) -> list[CitySummary]:
    predicates = []
    parameters = []
    if state_code is not None:
        predicates.append(sql.SQL("state_code = %s"))
        parameters.append(state_code)
    if name_query is not None:
        predicates.append(sql.SQL("strpos(lower(name), lower(%s)) > 0"))
        parameters.append(name_query)
    if ibge_code is not None:
        predicates.append(sql.SQL("ibge_code = %s"))
        parameters.append(ibge_code)
    predicate = sql.SQL("WHERE ") + sql.SQL(" AND ").join(predicates) if predicates else sql.SQL("")
    parameters.extend((limit, offset))
    statement = sql.SQL("""
        SELECT id, name, state_code, country_code, ibge_code
        FROM public.cities
        {predicate}
        ORDER BY state_code COLLATE "C", name COLLATE "C", id
        LIMIT %s OFFSET %s
    """).format(predicate=predicate)
    with _readonly_connection(dsn) as connection:
        records = connection.execute(statement, parameters).fetchall()
    return [CitySummary.model_validate(record) for record in records]



def get_city(dsn: str, city_id: UUID) -> CitySummary | None:
    with _readonly_connection(dsn) as connection:
        record = connection.execute("""
            SELECT id, name, state_code, country_code, ibge_code
            FROM public.cities
            WHERE id = %s
        """, (city_id,)).fetchone()
    return None if record is None else CitySummary.model_validate(record)


def get_city_provenance(dsn: str, city_id: UUID) -> CityProvenance | None:
    with _readonly_connection(dsn) as connection:
        record = connection.execute("""
            SELECT c.id AS city_id,i.source_url,i.payload_sha256,i.record_count,
                   i.retrieved_at,i.imported_at
            FROM public.cities c
            LEFT JOIN public.ibge_municipal_imports i ON i.id=c.ibge_import_id
            WHERE c.id=%s
        """, (city_id,)).fetchone()
    return None if record is None else CityProvenance.model_validate(record)

def get_boundary_provenance(dsn: str, city_id: UUID) -> BoundaryProvenance | None:
    with _readonly_connection(dsn) as connection:
        row = connection.execute("""
            SELECT c.id AS city_id,
                CASE WHEN c.has_legacy_boundary THEN 'LEGACY'
                     WHEN b.city_id IS NOT NULL THEN 'IBGE_SIMPLIFIED' ELSE 'UNKNOWN' END AS status,
                c.ibge_code,b.source_url,b.source_version,b.payload_sha256,b.retrieved_at,b.imported_at
            FROM public.cities c LEFT JOIN public.municipal_boundaries b
                ON b.city_id=c.id AND NOT c.has_legacy_boundary WHERE c.id=%s
        """,(city_id,)).fetchone()
    return None if row is None else BoundaryProvenance.model_validate(row)
