"""Local observation submission, not a live price quote or public write API."""
import argparse
from datetime import datetime, timezone
from decimal import Decimal
import json
import os
import re
import sys
import unicodedata
from uuid import UUID, uuid4

import psycopg
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from cidade360.local_submission import MAX_BYTES, read_submission, validate_local_dsn


class PriceSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    place_id: UUID
    source_id: UUID
    item_name: str = Field(min_length=2, max_length=180)
    normalized_item_key: str = Field(min_length=1, max_length=180,
                                    pattern=r"^[a-z0-9]+(?:[-_.][a-z0-9]+)*$")
    amount: Decimal
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    unit: str = Field(min_length=1, max_length=40)
    observed_at: datetime
    valid_until: datetime | None = None

    @field_validator("item_name", "normalized_item_key", "unit", "currency", mode="before")
    @classmethod
    def exact_printable_text(cls, value):
        if (not isinstance(value, str) or value.strip() != value
                or any(unicodedata.category(c).startswith("C") for c in value)):
            raise ValueError("Texto inválido.")
        return value

    @field_validator("amount", mode="before")
    @classmethod
    def parse_money(cls, value):
        # NUMERIC(12,2): ten digits before the point, at most two after.
        # Never parse a JSON float, silently round, or accept scientific notation.
        if not isinstance(value, str) or not re.fullmatch(
                r"(?:0|[1-9][0-9]{0,9})(?:\.[0-9]{1,2})?", value):
            raise ValueError("Valor deve ser uma string decimal positiva.")
        amount = Decimal(value)
        if amount <= 0:
            raise ValueError("Valor deve ser positivo.")
        return amount

    @field_validator("observed_at", "valid_until", mode="before")
    @classmethod
    def parse_timestamp(cls, value):
        if value is None:
            return value
        if not isinstance(value, str) or not re.fullmatch(
                r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
                r"(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})", value):
            raise ValueError("Instante ISO 8601 com fuso explícito obrigatório.")
        # Python fromisoformat accepts offset minutes >= 60 by normalization.
        if value[-1] != "Z" and int(value[-2:]) >= 60:
            raise ValueError("Offset de fuso inválido.")
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise ValueError("Instante requer fuso.")
        # Reject extremes whose UTC conversion would fall outside datetime range.
        try:
            return parsed.astimezone(timezone.utc)
        except OverflowError as error:
            raise ValueError("Instante fora do intervalo suportado.") from error

    @model_validator(mode="after")
    def valid_interval(self):
        if self.observed_at > datetime.now(timezone.utc):
            raise ValueError("Observação futura.")
        if self.valid_until is not None and self.valid_until <= self.observed_at:
            raise ValueError("Validade deve ser posterior à observação.")
        return self


def insert_pending(dsn, item: PriceSubmission):
    observation_id = uuid4()
    with psycopg.connect(dsn, host="127.0.0.1", hostaddr="127.0.0.1",
                         connect_timeout=3, options="-c statement_timeout=3000") as connection:
        connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        privileges = connection.execute("""
            SELECT pg_has_role(current_user, 'cidade360_price_submitter', 'MEMBER')
                AND NOT has_column_privilege('public.price_observations','verification_status','INSERT')
                AND NOT has_table_privilege('public.price_observations','DELETE,TRUNCATE')
                AND NOT has_any_column_privilege('public.price_observations','UPDATE,SELECT')
        """).fetchone()
        if not privileges or privileges[0] is not True:
            raise ValueError("Use a identidade restrita de submissão de preços.")
        result = connection.execute("""
            INSERT INTO public.price_observations
                (id,place_id,source_id,item_name,normalized_item_key,
                 amount,currency,unit,observed_at,valid_until)
            SELECT %s,p.id,s.id,%s,%s,%s,%s,%s,%s,%s
            FROM public.places p
            JOIN public.categories c ON c.id=p.category_id AND c.is_active
            JOIN public.data_sources ps ON ps.id=p.source_id AND ps.is_active
            JOIN public.data_sources s ON s.id=%s AND s.is_active
            WHERE p.id=%s AND p.status='ACTIVE' AND %s <= CURRENT_TIMESTAMP
        """, (observation_id, item.item_name, item.normalized_item_key,
              item.amount, item.currency, item.unit, item.observed_at, item.valid_until,
              item.source_id, item.place_id, item.observed_at))
        if result.rowcount != 1:
            raise ValueError("Lugar, categoria, fonte ou instante inválido.")
    return {"id": str(observation_id), "status": "PENDING"}


def run(stdin, stdout, stderr, dsn, *, validate_only=False):
    try:
        item = PriceSubmission.model_validate(read_submission(stdin.read(MAX_BYTES + 1)))
        if not validate_only:
            validate_local_dsn(dsn)
    except (ValueError, psycopg.Error, RecursionError):
        print("Entrada ou configuração local inválida.", file=stderr)
        return 2
    if validate_only:
        print(json.dumps({"valid": True}), file=stdout)
        return 0
    try:
        result = insert_pending(dsn, item)
    except ValueError:
        print("Identidade, referência ou instante inválido.", file=stderr)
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
                        help="Submete a observação pendente (também o modo legado sem opção).")
    args = parser.parse_args()
    return run(sys.stdin.buffer, sys.stdout, sys.stderr,
               os.environ.get("CIDADE360_PRICE_REGISTRATION_DSN", ""),
               validate_only=args.validate)


if __name__ == "__main__":
    sys.exit(main())
