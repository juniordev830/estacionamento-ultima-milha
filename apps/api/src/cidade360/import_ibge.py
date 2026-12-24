"""Explicit offline import of a reviewed municipal snapshot from IBGE Localidades."""
import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
import re
import sys
import unicodedata
from uuid import uuid4

import psycopg

from cidade360.local_submission import _unique_fields, validate_local_dsn

SOURCE_URL = "https://servicodados.ibge.gov.br/api/v1/localidades/municipios"
MAX_BYTES = 8_000_000
MAX_RECORDS = 10_000
UF_CODES = {
    11:"RO",12:"AC",13:"AM",14:"RR",15:"PA",16:"AP",17:"TO",
    21:"MA",22:"PI",23:"CE",24:"RN",25:"PB",26:"PE",27:"AL",28:"SE",29:"BA",
    31:"MG",32:"ES",33:"RJ",35:"SP",41:"PR",42:"SC",43:"RS",
    50:"MS",51:"MT",52:"GO",53:"DF",
}


@dataclass(frozen=True, order=True)
class Municipality:
    code: str
    name: str
    uf: str


def _reject_constant(value):
    raise ValueError("Constante JSON inválida.")


def parse_snapshot(raw):
    if not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("Tamanho inválido.")
    records = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_fields,
                         parse_constant=_reject_constant)
    if not isinstance(records, list) or not 0 < len(records) <= MAX_RECORDS:
        raise ValueError("Lista inválida.")
    seen = set()
    rows = []
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("Registro inválido.")
        code, name = record.get("id"), record.get("nome")
        if type(code) is not int or not 1_000_000 <= code <= 9_999_999 or code in seen:
            raise ValueError("Código inválido ou repetido.")
        if (not isinstance(name, str) or not 2 <= len(name) <= 120
                or name != name.strip()
                or any(unicodedata.category(char).startswith("C") for char in name)):
            raise ValueError("Nome inválido.")
        states = set()
        for region, parent in (("microrregiao","mesorregiao"),
                               ("regiao-imediata","regiao-intermediaria")):
            try:
                if record[region] is None:
                    continue
                state = record[region][parent]["UF"]
                state_id, sigla = state["id"], state["sigla"]
                if (type(state_id) is not int or state_id not in UF_CODES
                        or sigla != UF_CODES[state_id] or state_id != code // 100000):
                    raise ValueError("UF não corresponde ao código.")
                states.add(sigla)
            except (KeyError, TypeError):
                raise ValueError("Estrutura de UF inválida.") from None
        if len(states) != 1:
            raise ValueError("UF ausente ou divergente.")
        rows.append(Municipality(str(code), name, states.pop()))
        seen.add(code)
    return sorted(rows)


def parse_retrieved_at(value):
    if not value or not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
            r"(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})", value):
        raise ValueError("Informe instante de coleta com fuso.")
    if not value.endswith("Z") and int(value[-2:]) >= 60:
        raise ValueError("Fuso inválido.")
    try:
        result = datetime.fromisoformat(value.replace("Z","+00:00")).astimezone(timezone.utc)
    except OverflowError as error:
        raise ValueError("Instante inválido.") from error
    if result > datetime.now(timezone.utc):
        raise ValueError("Coleta futura.")
    return result


def identity_name(name):
    return unicodedata.normalize("NFC", name.strip()).casefold()


def import_snapshot(dsn, rows, digest, retrieved_at):
    """Atomically append only missing codes, retaining every existing city intact."""
    with psycopg.connect(dsn, host="127.0.0.1", hostaddr="127.0.0.1",
                         connect_timeout=3, options="-c statement_timeout=5000 -c lock_timeout=3000") as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        allowed = conn.execute("""
            SELECT pg_has_role(current_user,'cidade360_ibge_importer','MEMBER')
                AND NOT has_any_column_privilege('public.cities','UPDATE')
                AND NOT has_column_privilege('public.cities','boundary','INSERT')
                AND NOT has_table_privilege('public.cities','DELETE,TRUNCATE')
                AND NOT has_any_column_privilege('public.ibge_municipal_imports','UPDATE')
                AND NOT has_column_privilege('public.ibge_municipal_imports','source_url','INSERT')
                AND NOT has_column_privilege('public.ibge_municipal_imports','imported_at','INSERT')
                AND NOT has_table_privilege('public.ibge_municipal_imports','DELETE,TRUNCATE')
        """).fetchone()
        if not allowed or allowed[0] is not True:
            raise ValueError("Identidade local inválida.")
        existing = conn.execute("""
            SELECT ibge_code,name,state_code FROM public.cities
            WHERE ibge_code IS NULL OR ibge_code::text=ANY(%s)
        """, ([row.code for row in rows],)).fetchall()
        coded = {code:(name,uf) for code,name,uf in existing if code is not None}
        unassigned = {(identity_name(name), uf) for code,name,uf in existing if code is None}
        new_rows = []
        for row in rows:
            if row.code in coded:
                if coded[row.code] != (row.name,row.uf):
                    raise ValueError("Conflito cadastral por código IBGE.")
            else:
                if (identity_name(row.name),row.uf) in unassigned:
                    raise ValueError("Homônimo local sem código; reconciliação manual necessária.")
                new_rows.append(row)
        previous = conn.execute("""
            SELECT id,record_count FROM public.ibge_municipal_imports
            WHERE payload_sha256=%s
        """,(digest,)).fetchone()
        if previous is None:
            batch_id = uuid4()
            conn.execute("""
                INSERT INTO public.ibge_municipal_imports
                    (id,payload_sha256,record_count,retrieved_at)
                VALUES (%s,%s,%s,%s)
            """, (batch_id,digest,len(rows),retrieved_at))
        else:
            batch_id, count = previous
            if count != len(rows):
                raise ValueError("Registro de proveniência inconsistente.")
        with conn.cursor() as cursor:
            cursor.executemany("""
                INSERT INTO public.cities
                    (ibge_code,name,state_code,country_code,timezone,ibge_import_id)
                VALUES (%s,%s,%s,'BR',NULL,%s)
            """, [(row.code,row.name,row.uf,batch_id) for row in new_rows])
    return {"import_id":str(batch_id),"inserted":len(new_rows),"preserved":len(rows)-len(new_rows)}


def run(argv, stdin, stdout, stderr, dsn):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--validate",action="store_true",help="Valida stdin sem acessar banco ou rede.")
    mode.add_argument("--apply",action="store_true",help="Insere snapshot conferido em banco local.")
    parser.add_argument("--expected-sha256")
    parser.add_argument("--retrieved-at")
    try:
        args = parser.parse_args(argv)
    except SystemExit as error:
        return error.code
    try:
        raw = stdin.read(MAX_BYTES+1)
        rows = parse_snapshot(raw)
        digest = sha256(raw).hexdigest()
        counts = {}
        for row in rows:
            counts[row.uf] = counts.get(row.uf,0)+1
        summary = {"source_url":SOURCE_URL,"payload_sha256":digest,
                   "records":len(rows),"states":dict(sorted(counts.items())),
                   "all_27_ufs":len(counts)==27}
        if args.apply:
            if args.expected_sha256 != digest:
                raise ValueError("SHA-256 não corresponde ao arquivo conferido.")
            retrieved_at = parse_retrieved_at(args.retrieved_at)
            validate_local_dsn(dsn)
            summary.update(import_snapshot(dsn,rows,digest,retrieved_at))
        elif args.expected_sha256 is not None or args.retrieved_at is not None:
            raise ValueError("Parâmetros de aplicação não são usados na validação.")
    except (ValueError, RecursionError):
        print("Entrada, identidade ou conflito cadastral inválido; importação não confirmada.",file=stderr)
        return 2
    except psycopg.Error:
        print("Banco indisponível ou conflito de transação; confira antes de repetir.",file=stderr)
        return 1
    print(json.dumps(summary),file=stdout)
    return 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:],sys.stdin.buffer,sys.stdout,sys.stderr,
                 os.environ.get("CIDADE360_IBGE_IMPORT_DSN","")))
