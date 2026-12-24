"""Offline normalized import of reviewed public institutional place records."""
import argparse
from hashlib import sha256
import json
import os
import re
import sys
import unicodedata
from typing import Literal
from uuid import UUID, uuid4

import psycopg
from pydantic import BaseModel, ConfigDict, Field, field_validator

from cidade360.import_ibge import UF_CODES, _reject_constant, parse_retrieved_at
from cidade360.local_submission import _unique_fields, validate_local_dsn
from cidade360.provision_catalog import SourceSubmission
from cidade360.register_place import PlaceSubmission

MAX_BYTES = 2_000_000
MAX_RECORDS = 500


class PublicPlace(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider_id: str = Field(min_length=1,max_length=120,pattern=r"^[A-Za-z0-9][-_.:A-Za-z0-9]*$")
    category_slug: str = Field(min_length=1,max_length=120,pattern=r"^[a-z0-9]+(?:[-_.][a-z0-9]+)*$")
    name: str = Field(min_length=2,max_length=160)
    latitude: float = Field(ge=-90,le=90,allow_inf_nan=False)
    longitude: float = Field(ge=-180,le=180,allow_inf_nan=False)
    kind: Literal["PUBLIC_INSTITUTION"]

    @field_validator("latitude","longitude",mode="before")
    @classmethod
    def number(cls,value):
        return PlaceSubmission.require_json_number(value)

    @field_validator("name",mode="before")
    @classmethod
    def name_text(cls,value):
        value = PlaceSubmission.reject_controls(value)
        if value != value.strip() or not value:
            raise ValueError("Nome público inválido.")
        return unicodedata.normalize("NFC",value)


class ImportBundle(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_id: UUID
    ibge_code: str = Field(pattern=r"^[0-9]{7}$")
    dataset_url: str = Field(max_length=1000)
    license_url: str = Field(max_length=1000)
    dataset_version: str = Field(min_length=1,max_length=100)
    upstream_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    retrieved_at: str
    records: list[PublicPlace] = Field(min_length=1,max_length=MAX_RECORDS)

    @field_validator("dataset_url","license_url",mode="before")
    @classmethod
    def url(cls,value):
        if value is None:
            raise ValueError("URL explícita obrigatória.")
        return SourceSubmission.clean_https_url(value)

    @field_validator("dataset_version",mode="before")
    @classmethod
    def printable(cls,value):
        return SourceSubmission.printable_text(value)

    @field_validator("ibge_code")
    @classmethod
    def code(cls,value):
        if int(value[:2]) not in UF_CODES:
            raise ValueError("Código municipal inválido.")
        return value


def parse_bundle(raw):
    if not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("Tamanho inválido.")
    bundle = ImportBundle.model_validate(json.loads(raw.decode("utf-8"),
        object_pairs_hook=_unique_fields,parse_constant=_reject_constant))
    parse_retrieved_at(bundle.retrieved_at)
    ids = [record.provider_id for record in bundle.records]
    if len(set(ids)) != len(ids):
        raise ValueError("Identificador duplicado.")
    return bundle


def record_hash(bundle, record):
    canonical = json.dumps({"ibge_code":bundle.ibge_code,"record":record.model_dump()},
                           ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf-8")
    return sha256(canonical).hexdigest()


def import_places(dsn,bundle,digest):
    with psycopg.connect(dsn,host="127.0.0.1",hostaddr="127.0.0.1",connect_timeout=3,
                         options="-c statement_timeout=5000 -c lock_timeout=3000") as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        allowed = conn.execute("""
            SELECT pg_has_role(current_user,'cidade360_public_place_importer','MEMBER')
             AND NOT has_any_column_privilege('public.places','UPDATE,SELECT')
             AND NOT has_column_privilege('public.places','status','INSERT')
             AND NOT has_column_privilege('public.places','last_verified_at','INSERT')
             AND NOT has_table_privilege('public.places','DELETE,TRUNCATE')
             AND NOT has_any_column_privilege('public.public_place_imports','UPDATE')
             AND NOT has_table_privilege('public.public_place_imports','DELETE,TRUNCATE')
        """).fetchone()
        if not allowed or allowed[0] is not True:
            raise ValueError("Identidade inválida.")
        source = conn.execute("""
            SELECT attribution FROM public.data_sources
            WHERE id=%s AND is_active AND source_type='PUBLIC' AND registry_key IS NOT NULL
                AND reviewed_at <= CURRENT_TIMESTAMP AND base_url=%s AND license_url=%s
                AND attribution IS NOT NULL AND btrim(attribution)<>''
        """,(bundle.source_id,bundle.dataset_url,bundle.license_url)).fetchone()
        if not source:
            raise ValueError("Fonte pública/licença revisada obrigatória.")
        inserted = preserved = 0
        for record in bundle.records:
            row = conn.execute("""
                SELECT record_sha256,dataset_url,license_url,attribution
                FROM public.public_place_imports WHERE source_id=%s AND provider_id=%s
            """,(bundle.source_id,record.provider_id)).fetchone()
            item_hash = record_hash(bundle,record)
            if row:
                if row != (item_hash,bundle.dataset_url,bundle.license_url,source[0]):
                    raise ValueError("Registro existente divergente.")
                preserved += 1
                continue
            place_id = uuid4()
            result = conn.execute("""
                INSERT INTO public.places(id,city_id,category_id,source_id,provider_place_id,name,location)
                SELECT %s,c.id,cat.id,%s,%s,%s,ST_SetSRID(ST_MakePoint(%s,%s),4326)::geography
                FROM public.cities c LEFT JOIN public.municipal_boundaries b ON b.city_id=c.id
                JOIN public.categories cat ON cat.slug=%s AND cat.is_active
                WHERE c.ibge_code=%s AND c.state_code=%s AND CASE
                    WHEN COALESCE(c.boundary,b.boundary) IS NULL THEN FALSE
                    WHEN NOT ST_IsValid(COALESCE(c.boundary,b.boundary)) THEN FALSE
                    ELSE ST_Covers(COALESCE(c.boundary,b.boundary),ST_SetSRID(ST_MakePoint(%s,%s),4326)) END
            """,(place_id,bundle.source_id,record.provider_id,record.name,record.longitude,record.latitude,
                  record.category_slug,bundle.ibge_code,UF_CODES[int(bundle.ibge_code[:2])],record.longitude,record.latitude))
            if result.rowcount != 1:
                raise ValueError("Categoria, município ou limite geográfico inválido.")
            conn.execute("""
                INSERT INTO public.public_place_imports(place_id,source_id,provider_id,dataset_url,dataset_version,
                    license_url,attribution,upstream_sha256,payload_sha256,record_sha256,retrieved_at)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """,(place_id,bundle.source_id,record.provider_id,bundle.dataset_url,bundle.dataset_version,
                  bundle.license_url,source[0],bundle.upstream_sha256,digest,item_hash,
                  parse_retrieved_at(bundle.retrieved_at)))
            inserted += 1
    return {"inserted":inserted,"preserved":preserved}


def run(argv,stdin,stdout,stderr,dsn):
    parser=argparse.ArgumentParser(description=__doc__)
    action=parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--validate",action="store_true")
    action.add_argument("--apply",action="store_true")
    parser.add_argument("--expected-sha256")
    args=parser.parse_args(argv)
    try:
        raw=stdin.read(MAX_BYTES+1)
        bundle=parse_bundle(raw)
        digest=sha256(raw).hexdigest()
        report={"count":len(bundle.records),"payload_sha256":digest,"structure_valid":True}
        if args.apply:
            if args.expected_sha256 != digest:
                raise ValueError("Hash divergente.")
            validate_local_dsn(dsn)
            report.update(import_places(dsn,bundle,digest))
    except (ValueError,RecursionError,OverflowError):
        print("Entrada, fonte, conflito ou limite inválido.",file=stderr)
        return 2
    except psycopg.Error:
        print("Banco indisponível/conflito; confira antes de repetir.",file=stderr)
        return 1
    print(json.dumps(report),file=stdout)
    return 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:],sys.stdin.buffer,sys.stdout,sys.stderr,
                 os.environ.get("CIDADE360_PUBLIC_PLACE_IMPORT_DSN","")))
