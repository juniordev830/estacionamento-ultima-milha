"""Local, append-only submission of public points of interest for review."""
import json
import os
import sys
import unicodedata
from uuid import UUID, uuid4

import psycopg
from psycopg.conninfo import conninfo_to_dict
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

MAX_BYTES = 16_384


class PlaceSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    city_id: UUID
    category_id: UUID
    source_id: UUID
    name: str = Field(min_length=2, max_length=160)
    # Address is deliberately excluded: a review must distinguish a public
    # business address from private residential information before publication.
    latitude: float = Field(ge=-90, le=90, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, allow_inf_nan=False)

    @field_validator("latitude", "longitude", mode="before")
    @classmethod
    def require_json_number(cls, value):
        if type(value) not in (int, float):
            raise ValueError("Coordenada deve ser um número JSON.")
        return value

    @field_validator("name", mode="before")
    @classmethod
    def reject_controls(cls, value):
        if not isinstance(value, str) or any(unicodedata.category(c).startswith("C") for c in value):
            raise ValueError("Nome inválido.")
        return value


def _unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Chave JSON duplicada.")
        result[key] = value
    return result


def parse_submission(raw):
    if len(raw) > MAX_BYTES:
        raise ValueError("Entrada excede o limite.")
    return PlaceSubmission.model_validate(json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_fields))


def validate_local_dsn(dsn):
    settings = conninfo_to_dict(dsn)
    if (settings.get("host") != "127.0.0.1"
            or settings.get("hostaddr") not in (None, "127.0.0.1")
            or "service" in settings
            or not settings.get("dbname") or not settings.get("user")):
        raise ValueError("Banco local não configurado.")
    return settings


def insert_pending(dsn, item: PlaceSubmission):
    """Insert one candidate, never set approval/status or overwrite a place."""
    item_id = uuid4()
    with psycopg.connect(dsn, host="127.0.0.1", hostaddr="127.0.0.1",
                         connect_timeout=3, options="-c statement_timeout=3000") as connection:
        connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        privileges = connection.execute("""
            SELECT pg_has_role(current_user, 'cidade360_place_submitter', 'MEMBER')
                AND NOT has_column_privilege('public.places','status','INSERT')
                AND NOT has_table_privilege('public.places','DELETE')
                AND NOT has_any_column_privilege('public.places','UPDATE')
        """).fetchone()
        if not privileges or privileges[0] is not True:
            raise ValueError("Use a identidade restrita para submissões.")
        match = connection.execute("""
            SELECT CASE WHEN city.boundary IS NULL THEN NULL
                        WHEN NOT ST_IsValid(city.boundary) THEN FALSE
                        ELSE ST_Covers(city.boundary,
                              ST_SetSRID(ST_MakePoint(%s, %s),4326)) END
            FROM public.cities city
            JOIN public.categories cat ON cat.id=%s AND cat.is_active
            JOIN public.data_sources src ON src.id=%s AND src.is_active
            WHERE city.id=%s
        """, (item.longitude, item.latitude, item.category_id, item.source_id, item.city_id)).fetchone()
        if match is None or match[0] is False:
            raise ValueError("Referência inválida ou coordenada fora do município.")
        connection.execute("""
            INSERT INTO public.places (id,city_id,category_id,source_id,name,location)
            VALUES (%s,%s,%s,%s,%s,ST_SetSRID(ST_MakePoint(%s,%s),4326)::geography)
        """, (item_id, item.city_id, item.category_id, item.source_id, item.name,
              item.longitude, item.latitude))
    return {"id": str(item_id), "status": "PENDING",
            "municipal_boundary_checked": match[0] is True}


def run(stdin, stdout, stderr, dsn):
    try:
        item = parse_submission(stdin.read(MAX_BYTES + 1))
        validate_local_dsn(dsn)
    except (ValueError, ValidationError, psycopg.Error, RecursionError):
        print("Entrada ou configuração local inválida.", file=stderr)
        return 2
    try:
        result = insert_pending(dsn, item)
    except ValueError:
        print("Identidade, referência ou coordenada inválida.", file=stderr)
        return 2
    except psycopg.Error:
        print("Cadastro indisponível; não confirme a publicação.", file=stderr)
        return 1
    print(json.dumps(result), file=stdout)
    return 0


if __name__ == "__main__":
    sys.exit(run(sys.stdin.buffer, sys.stdout, sys.stderr,
                 os.environ.get("CIDADE360_REGISTRATION_DSN", "")))
