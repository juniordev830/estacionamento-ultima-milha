"""Local, append-only product master and source equivalence candidate submission."""
import argparse
from datetime import datetime
import json
import os
import sys
from uuid import UUID, uuid4

import psycopg
from pydantic import BaseModel, ConfigDict, Field, field_validator

from cidade360.local_submission import MAX_BYTES, read_submission, validate_local_dsn
from cidade360.register_price import PriceSubmission

KEY_PATTERN = r"^[a-z0-9]+(?:[-_.][a-z0-9]+)*$"


class ProductCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_key: str = Field(min_length=1, max_length=100, pattern=KEY_PATTERN)
    category_id: UUID
    name: str = Field(min_length=2, max_length=180)
    variant: str = Field(min_length=1, max_length=180)
    unit: str = Field(min_length=1, max_length=40)

    @field_validator("product_key", "name", "variant", "unit", mode="before")
    @classmethod
    def printable(cls, value):
        return PriceSubmission.exact_printable_text(value)


class EquivalenceCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_id: UUID
    source_id: UUID
    item_key: str = Field(min_length=1, max_length=180, pattern=KEY_PATTERN)
    unit: str = Field(min_length=1, max_length=40)
    observed_from: datetime

    @field_validator("item_key", "unit", mode="before")
    @classmethod
    def printable(cls, value):
        return PriceSubmission.exact_printable_text(value)

    @field_validator("observed_from", mode="before")
    @classmethod
    def timestamp(cls, value):
        return PriceSubmission.parse_timestamp(value)


def submit(dsn, candidate):
    with psycopg.connect(dsn, host="127.0.0.1", hostaddr="127.0.0.1",
                         connect_timeout=3, options="-c statement_timeout=5000 -c lock_timeout=3000") as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        allowed = conn.execute("""
            SELECT pg_has_role(current_user,'cidade360_product_submitter','MEMBER')
              AND NOT has_any_column_privilege('public.product_masters','UPDATE')
              AND NOT has_any_column_privilege('public.product_equivalences','UPDATE')
              AND NOT has_table_privilege('public.product_masters','DELETE,TRUNCATE')
              AND NOT has_table_privilege('public.product_equivalences','DELETE,TRUNCATE')
              AND NOT EXISTS (
                SELECT 1 FROM (VALUES ('product_masters'),('product_equivalences')) t(name)
                CROSS JOIN (VALUES ('is_active'),('reviewed_at'),('review_basis')) c(name)
                WHERE has_column_privilege('public.'||t.name,c.name,'INSERT')
              )
        """).fetchone()
        if not allowed or allowed[0] is not True:
            raise ValueError("Identidade inválida.")
        if isinstance(candidate, ProductCandidate):
            values = (candidate.category_id, candidate.name, candidate.variant, candidate.unit)
            row = conn.execute("""
                SELECT id,category_id,name,variant,unit,is_active,reviewed_at
                FROM public.product_masters WHERE product_key=%s
            """, (candidate.product_key,)).fetchone()
            if row is None:
                if not conn.execute("SELECT 1 FROM public.categories WHERE id=%s AND is_active",
                                    (candidate.category_id,)).fetchone():
                    raise ValueError("Categoria inválida.")
                identifier = uuid4()
                conn.execute("""
                    INSERT INTO public.product_masters(id,product_key,category_id,name,variant,unit)
                    VALUES (%s,%s,%s,%s,%s,%s)
                """, (identifier, candidate.product_key, *values))
        else:
            values = (candidate.product_id, candidate.observed_from)
            row = conn.execute("""
                SELECT id,product_id,observed_from,is_active,reviewed_at
                FROM public.product_equivalences WHERE source_id=%s AND item_key=%s AND unit=%s
            """, (candidate.source_id, candidate.item_key, candidate.unit)).fetchone()
            if row is None:
                if not conn.execute("""
                    SELECT 1 FROM public.product_masters m
                    JOIN public.categories c ON c.id=m.category_id AND c.is_active
                    JOIN public.data_sources s ON s.id=%s AND s.is_active
                    WHERE m.id=%s AND m.unit=%s AND m.is_active
                """, (candidate.source_id, candidate.product_id, candidate.unit)).fetchone():
                    raise ValueError("Produto, unidade ou fonte inválida.")
                identifier = uuid4()
                conn.execute("""
                    INSERT INTO public.product_equivalences(id,product_id,source_id,item_key,unit,observed_from)
                    VALUES (%s,%s,%s,%s,%s,%s)
                """, (identifier, candidate.product_id, candidate.source_id, candidate.item_key,
                      candidate.unit, candidate.observed_from))
        if row:
            if row[1:-2] != values:
                raise ValueError("Conflito; não altere definição histórica.")
            status = "ACTIVE" if row[-2] else ("INACTIVE" if row[-1] else "PENDING_REVIEW")
            return {"id": str(row[0]), "inserted": 0, "status": status}
    return {"id": str(identifier), "inserted": 1, "status": "PENDING_REVIEW"}


def run(argv, stdin, stdout, stderr, dsn):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("product", "equivalence"))
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--validate", action="store_true")
    action.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    try:
        model = ProductCandidate if args.kind == "product" else EquivalenceCandidate
        candidate = model.model_validate(read_submission(stdin.read(MAX_BYTES + 1)))
        report = {"kind": args.kind, "valid": True}
        if args.apply:
            validate_local_dsn(dsn)
            report.update(submit(dsn, candidate))
    except (ValueError, RecursionError):
        print("Entrada, identidade ou referência inválida.", file=stderr)
        return 2
    except psycopg.Error:
        print("Banco indisponível ou conflito de transação; confira antes de repetir.", file=stderr)
        return 1
    print(json.dumps(report), file=stdout)
    return 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:], sys.stdin.buffer, sys.stdout, sys.stderr,
                 os.environ.get("CIDADE360_PRODUCT_REGISTRATION_DSN", "")))
