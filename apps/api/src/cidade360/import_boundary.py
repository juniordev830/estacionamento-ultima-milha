"""Offline import of one reviewed, simplified municipal GeoJSON from IBGE API v3."""
import argparse
from hashlib import sha256
import json
import math
import os
import re
import sys

import psycopg

from cidade360.import_ibge import UF_CODES, parse_retrieved_at, _reject_constant
from cidade360.local_submission import _unique_fields, validate_local_dsn

MAX_BYTES = 8_000_000
MAX_POINTS = 200_000
VERSION = "IBGE Malhas API v3; qualidade maxima"


def source_url(code):
    return ("https://servicodados.ibge.gov.br/api/v3/malhas/municipios/" + code
            + "?formato=application/vnd.geo%2Bjson&qualidade=maxima")


def parse_boundary(raw, code, *, code_property="codarea"):
    if not re.fullmatch(r"[0-9]{7}", code) or int(code[:2]) not in UF_CODES:
        raise ValueError("Código municipal inválido.")
    if not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("Tamanho inválido.")
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_fields,
                      parse_constant=_reject_constant)
    if not isinstance(data, dict) or data.get("type") != "FeatureCollection" or "crs" in data:
        raise ValueError("Esperado GeoJSON RFC 7946 em lon/lat, sem CRS alternativo.")
    features = data.get("features")
    if not isinstance(features, list) or len(features) != 1:
        raise ValueError("Esperada exatamente uma feição.")
    f = features[0]
    if not isinstance(f, dict) or f.get("type") != "Feature" or "crs" in f:
        raise ValueError("Feição inválida.")
    props = f.get("properties")
    if not isinstance(props, dict) or str(props.get(code_property)) != code:
        raise ValueError("Código da feição divergente.")
    geom = f.get("geometry")
    if not isinstance(geom, dict) or set(geom) != {"type", "coordinates"}:
        raise ValueError("Geometria inválida.")
    if geom["type"] not in ("Polygon","MultiPolygon"):
        raise ValueError("Polygon ou MultiPolygon obrigatório.")
    polygons = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    if not isinstance(polygons, list) or not polygons:
        raise ValueError("Polígonos ausentes.")
    count = 0
    for polygon in polygons:
        if not isinstance(polygon, list) or not polygon:
            raise ValueError("Polígono inválido.")
        for ring in polygon:
            if not isinstance(ring, list) or len(ring) < 4 or ring[0] != ring[-1]:
                raise ValueError("Anel não fechado ou incompleto.")
            count += len(ring)
            if count > MAX_POINTS:
                raise ValueError("Limite de vértices excedido.")
            for p in ring:
                if (not isinstance(p, list) or len(p) != 2 or
                        any(type(v) not in (float, int) or not math.isfinite(v) for v in p)
                        or not (-75 <= p[0] <= -25 and -35 <= p[1] <= 6)):
                    raise ValueError("Coordenada lon/lat inválida.")
    return {"type":"MultiPolygon","coordinates":polygons}, count


def import_boundary(dsn, code, geometry, digest, retrieved_at):
    with psycopg.connect(dsn, host="127.0.0.1", hostaddr="127.0.0.1",
                         connect_timeout=3, options="-c statement_timeout=5000 -c lock_timeout=3000") as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        allowed = conn.execute("""
            SELECT pg_has_role(current_user,'cidade360_boundary_importer','MEMBER')
                AND NOT has_any_column_privilege('public.cities','UPDATE,INSERT')
                AND NOT has_table_privilege('public.cities','DELETE,TRUNCATE')
                AND NOT has_any_column_privilege('public.municipal_boundaries','UPDATE')
                AND NOT has_table_privilege('public.municipal_boundaries','DELETE,TRUNCATE')
                AND NOT has_column_privilege('public.municipal_boundaries','imported_at','INSERT')
        """).fetchone()
        if not allowed or allowed[0] is not True:
            raise ValueError("Identidade inválida.")
        city = conn.execute("""
            SELECT id,boundary IS NOT NULL,state_code FROM public.cities WHERE ibge_code=%s
        """,(code,)).fetchone()
        if not city or city[1] or city[2] != UF_CODES[int(code[:2])]:
            raise ValueError("Município ausente, divergente ou com limite legado.")
        existing = conn.execute("""
            SELECT payload_sha256,source_url,source_version FROM public.municipal_boundaries WHERE city_id=%s
        """,(city[0],)).fetchone()
        if existing:
            if existing != (digest,source_url(code),VERSION):
                raise ValueError("Limite existente divergente; revisão manual necessária.")
            return {"city_id":str(city[0]),"inserted":0}
        result = conn.execute("""
            INSERT INTO public.municipal_boundaries(city_id,ibge_code,source_url,source_version,
                payload_sha256,retrieved_at,boundary)
            SELECT %s,%s,%s,%s,%s,%s,g FROM (SELECT ST_GeomFromGeoJSON(%s) AS g) x
            WHERE ST_SRID(g)=4326 AND ST_NDims(g)=2 AND ST_IsValid(g)
                AND NOT ST_IsEmpty(g) AND ST_Area(g)>0
        """,(city[0],code,source_url(code),VERSION,digest,retrieved_at,json.dumps(geometry)))
        if result.rowcount != 1:
            raise ValueError("Geometria inválida.")
    return {"city_id":str(city[0]),"inserted":1}


def run(argv, stdin, stdout, stderr, dsn):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ibge-code", required=True)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--validate", action="store_true")
    action.add_argument("--apply", action="store_true")
    parser.add_argument("--expected-sha256")
    parser.add_argument("--retrieved-at")
    args = parser.parse_args(argv)
    try:
        raw = stdin.read(MAX_BYTES + 1)
        geometry, count = parse_boundary(raw, args.ibge_code)
        digest = sha256(raw).hexdigest()
        report = {"ibge_code":args.ibge_code,"payload_sha256":digest,"vertices":count,
                  "source_url":source_url(args.ibge_code),"source_version":VERSION,
                  "structure_valid":True,"postgis_validated":False}
        if args.apply:
            if args.expected_sha256 != digest:
                raise ValueError("Hash divergente.")
            retrieved_at = parse_retrieved_at(args.retrieved_at)
            validate_local_dsn(dsn)
            report.update(import_boundary(dsn,args.ibge_code,geometry,digest,retrieved_at))
            report["postgis_validated"] = True
    except (ValueError, RecursionError, OverflowError):
        print("Entrada, identidade, geometria ou conflito inválido.",file=stderr)
        return 2
    except psycopg.Error:
        print("Banco indisponível ou conflito de transação; confira antes de repetir.",file=stderr)
        return 1
    print(json.dumps(report),file=stdout)
    return 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:],sys.stdin.buffer,sys.stdout,sys.stderr,
                 os.environ.get("CIDADE360_BOUNDARY_IMPORT_DSN","")))
