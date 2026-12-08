"""Read the public CitySummary fields from the local catalog."""

import psycopg
from psycopg.rows import dict_row

from .schemas import CitySummary


def list_cities(dsn: str) -> list[CitySummary]:
    with psycopg.connect(
        dsn,
        connect_timeout=3,
        options="-c statement_timeout=3000",
        row_factory=dict_row,
    ) as connection:
        connection.read_only = True
        records = connection.execute("""
            SELECT id, name, state_code, country_code, ibge_code
            FROM public.cities
            ORDER BY state_code COLLATE "C", name COLLATE "C", id
        """).fetchall()
    return [CitySummary.model_validate(record) for record in records]
