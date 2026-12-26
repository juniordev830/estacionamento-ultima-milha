"""Local, append-only submission of public points of interest for review."""
import argparse
import json
import os
import sys
import unicodedata
from uuid import UUID, uuid4

import psycopg
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from cidade360.local_submission import MAX_BYTES, read_submission, validate_local_dsn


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


def parse_submission(raw):
    return PlaceSubmission.model_validate(read_submission(raw))


def insert_pending(dsn, item: PlaceSubmission):
    """Insert one candidate, never set approval/status or overwrite a place."""
    item_id = uuid4()
    with psycopg.connect(dsn, host="127.0.0.1", hostaddr="127.0.0.1",
                         connect_timeout=3, options="-c statement_timeout=3000") as connection:
        connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        privileges = connection.execute("""
            SELECT pg_has_role(current_user, 'cidade360_place_submitter', 'MEMBER')
                AND NOT has_table_privilege('public.places','DELETE,TRUNCATE')
                AND NOT has_any_column_privilege('public.places','SELECT,UPDATE')
                AND NOT EXISTS (
                    SELECT 1 FROM pg_catalog.pg_attribute AS column_info
                    WHERE column_info.attrelid='public.places'::regclass
                        AND column_info.attnum>0 AND NOT column_info.attisdropped
                        AND column_info.attname NOT IN ('id','city_id','category_id',
                            'source_id','name','location')
                        AND has_column_privilege('public.places',column_info.attname,'INSERT')
                )
        """).fetchone()
        if not privileges or privileges[0] is not True:
            raise ValueError("Use a identidade restrita para submissões.")
        match = connection.execute("""
            SELECT CASE WHEN COALESCE(city.boundary,b.boundary) IS NULL THEN NULL
                        WHEN NOT ST_IsValid(COALESCE(city.boundary,b.boundary)) THEN FALSE
                        ELSE ST_Covers(COALESCE(city.boundary,b.boundary),
                              ST_SetSRID(ST_MakePoint(%s, %s),4326)) END
            FROM public.cities city
            LEFT JOIN public.municipal_boundaries b ON b.city_id=city.id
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


def run(stdin, stdout, stderr, dsn, *, validate_only=False):
    try:
        item = parse_submission(stdin.read(MAX_BYTES + 1))
        if not validate_only:
            validate_local_dsn(dsn)
    except (ValueError, ValidationError, psycopg.Error, RecursionError):
        print("Entrada ou configuração local inválida.", file=stderr)
        return 2
    if validate_only:
        print(json.dumps({"valid": True}), file=stdout)
        return 0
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


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--validate", action="store_true",
                        help="Valida o JSON sem acessar ou modificar o banco.")
    action.add_argument("--apply", action="store_true",
                        help="Submete o candidato pendente (também o modo legado sem opção).")
    args = parser.parse_args()
    return run(sys.stdin.buffer, sys.stdout, sys.stderr,
               os.environ.get("CIDADE360_REGISTRATION_DSN", ""),
               validate_only=args.validate)


if __name__ == "__main__":
    sys.exit(main())
