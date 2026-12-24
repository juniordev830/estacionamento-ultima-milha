"""Explicit local pilot taxonomy and independent source submission."""
import argparse
from dataclasses import dataclass
import ipaddress
import json
import os
import re
import sys
import unicodedata
from typing import Literal
from urllib.parse import urlsplit
from uuid import uuid4

import psycopg
from pydantic import BaseModel, ConfigDict, Field, field_validator

from cidade360.local_submission import MAX_BYTES, read_submission, validate_local_dsn


@dataclass(frozen=True)
class Category:
    slug: str
    name: str
    parent_slug: str | None
    description: str


# Original, small taxonomy for the product; no third-party dataset or locations.
PILOT_CATEGORIES = (
    Category("alimentacao","Alimentação",None,"Estabelecimentos de alimentação."),
    Category("alimentacao-restaurantes","Restaurantes","alimentacao","Refeições e restaurantes."),
    Category("alimentacao-cafeterias","Cafeterias","alimentacao","Café e lanches."),
    Category("comercio","Comércio",None,"Comércio local."),
    Category("comercio-mercados","Mercados","comercio","Mercados e mercearias."),
    Category("comercio-lojas","Lojas","comercio","Lojas de produtos diversos."),
    Category("servicos","Serviços",None,"Serviços essenciais e cotidianos."),
    Category("servicos-oficinas","Oficinas","servicos","Manutenção e reparos."),
    Category("servicos-financeiros","Serviços financeiros","servicos","Atendimento financeiro."),
    Category("mobilidade","Mobilidade",None,"Pontos de apoio a deslocamentos."),
    Category("mobilidade-estacionamentos","Estacionamentos","mobilidade","Estacionamento de veículos."),
    Category("mobilidade-transporte","Transporte coletivo","mobilidade","Pontos de acesso ao transporte."),
    Category("turismo","Turismo",None,"Apoio e atrações turísticas."),
    Category("turismo-atracoes","Atrações","turismo","Locais de interesse turístico."),
    Category("turismo-hospedagem","Hospedagem","turismo","Estabelecimentos de hospedagem."),
    Category("saude","Saúde",None,"Locais de assistência e apoio à saúde."),
    Category("saude-farmacias","Farmácias","saude","Estabelecimentos farmacêuticos."),
    Category("saude-unidades","Unidades de saúde","saude","Locais de atendimento de saúde."),
    Category("lazer","Lazer e cultura",None,"Espaços de lazer e cultura."),
    Category("lazer-cultura","Cultura","lazer","Espaços culturais."),
    Category("lazer-parques","Parques","lazer","Parques e áreas de lazer."),
)


class SourceSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    registry_key: str = Field(min_length=1,max_length=100,pattern=r"^[a-z0-9]+(?:[-_.][a-z0-9]+)*$")
    name: str = Field(min_length=2,max_length=160)
    source_type: Literal["PUBLIC","PARTNER","BUSINESS","COMMUNITY","PROVIDER","MANUAL","ESTIMATED"]
    base_url: str | None = Field(max_length=1000)
    attribution: str = Field(min_length=1,max_length=500)
    license_url: str | None = Field(max_length=1000)
    terms_url: str | None = Field(max_length=1000)

    @field_validator("registry_key","name","attribution",mode="before")
    @classmethod
    def printable_text(cls,value):
        if (not isinstance(value,str) or value != value.strip()
                or any(unicodedata.category(c).startswith("C") for c in value)):
            raise ValueError("Texto inválido.")
        return value

    @field_validator("base_url","license_url","terms_url",mode="before")
    @classmethod
    def clean_https_url(cls,value):
        # Syntax only. No DNS resolution, requests, or claims about actual rights.
        if value is None:
            return value
        if (not isinstance(value,str) or not value.startswith("https://") or not value.isascii()
                or any(c.isspace() or ord(c)<32 or ord(c)==127 for c in value)
                or "?" in value or "#" in value or "\\" in value
                or re.search(r"%(?:0[0-9a-f]|1[0-9a-f]|7f)",value,re.I)):
            raise ValueError("URL inválida.")
        parsed = urlsplit(value)
        host=parsed.hostname or ""
        if (parsed.username is not None or parsed.password is not None or parsed.port not in (None,443)
                or not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+",host)
                or host.endswith((".local",".localhost",".internal",".lan"))
                or any(label.startswith("-") or label.endswith("-") or len(label)>63 for label in host.split("."))):
            raise ValueError("URL inválida.")
        try:
            ipaddress.ip_address(host)
        except ValueError:
            pass
        else:
            raise ValueError("Informe um nome de domínio, não um IP.")
        return value


def parse_source(raw):
    return SourceSubmission.model_validate(read_submission(raw))


def provision_categories(dsn):
    with psycopg.connect(dsn,host="127.0.0.1",hostaddr="127.0.0.1",connect_timeout=3,
                         options="-c statement_timeout=5000 -c lock_timeout=3000") as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        allowed=conn.execute("""
            SELECT pg_has_role(current_user,'cidade360_taxonomy_provisioner','MEMBER')
                AND NOT has_any_column_privilege('public.categories','UPDATE')
                AND NOT has_column_privilege('public.categories','is_active','INSERT')
                AND NOT has_table_privilege('public.categories','DELETE,TRUNCATE')
        """).fetchone()
        if not allowed or allowed[0] is not True:
            raise ValueError("Identidade de taxonomia inválida.")
        existing={row[1]:row for row in conn.execute("""
            SELECT id,slug,name,parent_id,description,is_active FROM public.categories
            WHERE slug=ANY(%s)
        """,([category.slug for category in PILOT_CATEGORIES],)).fetchall()}
        ids={}
        inserted=0
        for category in PILOT_CATEGORIES:
            parent=ids[category.parent_slug] if category.parent_slug else None
            row=existing.get(category.slug)
            if row:
                if row[2:] != (category.name,parent,category.description,True):
                    raise ValueError("Taxonomia existente divergente ou inativa.")
                ids[category.slug]=row[0]
                continue
            category_id=uuid4()
            conn.execute("""
                INSERT INTO public.categories(id,slug,name,parent_id,description)
                VALUES(%s,%s,%s,%s,%s)
            """,(category_id,category.slug,category.name,parent,category.description))
            ids[category.slug]=category_id
            inserted+=1
    return {"inserted":inserted,"preserved":len(ids)-inserted,
            "categories":{slug:str(category_id) for slug,category_id in ids.items()}}


def provision_source(dsn,item):
    with psycopg.connect(dsn,host="127.0.0.1",hostaddr="127.0.0.1",connect_timeout=3,
                         options="-c statement_timeout=5000 -c lock_timeout=3000") as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        allowed=conn.execute("""
            SELECT pg_has_role(current_user,'cidade360_source_submitter','MEMBER')
                AND NOT has_any_column_privilege('public.data_sources','UPDATE')
                AND NOT has_column_privilege('public.data_sources','is_active','INSERT')
                AND NOT has_column_privilege('public.data_sources','reviewed_at','INSERT')
                AND NOT has_column_privilege('public.data_sources','review_basis','INSERT')
                AND NOT has_table_privilege('public.data_sources','DELETE,TRUNCATE')
        """).fetchone()
        if not allowed or allowed[0] is not True:
            raise ValueError("Identidade de fonte inválida.")
        values=(item.name,item.source_type,item.base_url,item.attribution,item.license_url,item.terms_url)
        row=conn.execute("""
            SELECT id,name,source_type,base_url,attribution,license_url,terms_url,is_active,reviewed_at
            FROM public.data_sources WHERE registry_key=%s
        """,(item.registry_key,)).fetchone()
        if row:
            if row[1:7] != values:
                raise ValueError("Chave de fonte com metadados divergentes.")
            status="ACTIVE" if row[7] else ("INACTIVE" if row[8] is not None else "PENDING_REVIEW")
            return {"id":str(row[0]),"inserted":0,"status":status}
        legacy=conn.execute("""
            SELECT id FROM public.data_sources WHERE registry_key IS NULL
                AND source_type=%s AND lower(btrim(name))=lower(%s) LIMIT 1
        """,(item.source_type,item.name)).fetchone()
        if legacy:
            raise ValueError("Fonte legada homônima; requer reconciliação.")
        source_id=uuid4()
        conn.execute("""
            INSERT INTO public.data_sources
                (id,registry_key,name,source_type,base_url,attribution,license_url,terms_url)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
        """,(source_id,item.registry_key,*values))
    return {"id":str(source_id),"inserted":1,"status":"PENDING_REVIEW"}


def run(argv,stdin,stdout,stderr,taxonomy_dsn,source_dsn):
    parser=argparse.ArgumentParser(description=__doc__)
    target=parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--pilot-categories",action="store_true")
    target.add_argument("--source",action="store_true")
    action=parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--validate",action="store_true")
    action.add_argument("--apply",action="store_true")
    try:
        args=parser.parse_args(argv)
    except SystemExit as error:
        return error.code
    try:
        if args.pilot_categories:
            report={"taxonomy":"cidade360-piloto-v1","count":len(PILOT_CATEGORIES),
                    "hierarchy":[{"slug":c.slug,"name":c.name,"parent_slug":c.parent_slug,
                                  "description":c.description} for c in PILOT_CATEGORIES]}
            if args.apply:
                validate_local_dsn(taxonomy_dsn)
                report.update(provision_categories(taxonomy_dsn))
        else:
            item=parse_source(stdin.read(MAX_BYTES+1))
            report={"source_type":item.source_type,"license_supplied":item.license_url is not None,
                    "terms_supplied":item.terms_url is not None}
            if args.apply:
                validate_local_dsn(source_dsn)
                report.update(provision_source(source_dsn,item))
    except (ValueError,RecursionError):
        print("Entrada, identidade ou conflito de catálogo inválido.",file=stderr)
        return 2
    except psycopg.Error:
        print("Banco indisponível ou conflito de transação; confira antes de repetir.",file=stderr)
        return 1
    print(json.dumps(report),file=stdout)
    return 0


if __name__=="__main__":
    sys.exit(run(sys.argv[1:],sys.stdin.buffer,sys.stdout,sys.stderr,
                 os.environ.get("CIDADE360_TAXONOMY_DSN",""),
                 os.environ.get("CIDADE360_SOURCE_REGISTRATION_DSN","")))
