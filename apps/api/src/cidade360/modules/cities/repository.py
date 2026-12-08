"""Read the public CitySummary fields from the local catalog."""

from contextlib import contextmanager
from uuid import UUID

import psycopg
from psycopg.rows import dict_row

from .schemas import CitySummary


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


def list_cities(dsn: str, *, limit: int | None = None, offset: int = 0) -> list[CitySummary]:
    with _readonly_connection(dsn) as connection:
        records = connection.execute("""
            SELECT id, name, state_code, country_code, ibge_code
            FROM public.cities
            ORDER BY state_code COLLATE "C", name COLLATE "C", id
            LIMIT %s OFFSET %s
        """, (limit, offset)).fetchall()
    return [CitySummary.model_validate(record) for record in records]



def get_city(dsn: str, city_id: UUID) -> CitySummary | None:
    with _readonly_connection(dsn) as connection:
        record = connection.execute("""
            SELECT id, name, state_code, country_code, ibge_code
            FROM public.cities
            WHERE id = %s
        """, (city_id,)).fetchone()
    return None if record is None else CitySummary.model_validate(record)
