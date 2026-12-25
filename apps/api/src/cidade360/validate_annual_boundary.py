"""Validate an offline IBGE MMD RN 2023 archive and its municipality conversion."""
import argparse
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from zipfile import ZipFile

import psycopg

from cidade360.import_boundary import MAX_BYTES, parse_boundary
from cidade360.local_submission import validate_local_dsn

BASE = "RN_Municipios_2023"
ARCHIVE_BYTES = 848682
ARCHIVE_SHA256 = "84e30c80f3d0638cc1cc4621e0096ed46f454f47f25b488057bd26f660c7dc46"
SOURCE_URL = ("https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/"
              "malhas_municipais/municipio_2023/UFs/RN/RN_Municipios_2023.zip")
METHOD_URL = "https://www.ibge.gov.br/biblioteca/visualizacao/livros/liv102152.pdf"
ATTRIBUTION = ("IBGE, Malha Municipal Digital 2023, Rio Grande do Norte; "
               "recorte municipal e transformação EPSG:4674 para EPSG:4326; "
               "licença compatível com CC BY 4.0, conforme nota metodológica, p. 8.")


def convert_annual(raw, code):
    """Convert only the reviewed archive, not arbitrary user-provided shapefiles."""
    if not re.fullmatch(r"24[0-9]{5}", code):
        raise ValueError("Código municipal do RN inválido.")
    if len(raw) != ARCHIVE_BYTES or sha256(raw).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("ZIP não corresponde à edição RN 2023 conferida.")
    # Only bytes from the fixed reviewed ZIP reach GDAL. Do not extract paths
    # from user input, the PDF, or any other archive member.
    with tempfile.TemporaryDirectory(prefix="cidade360-mmd-") as temp:
        directory = Path(temp)
        with ZipFile(io.BytesIO(raw)) as archive:
            for extension in ("shp", "shx", "dbf", "prj", "cpg"):
                filename = f"{BASE}.{extension}"
                (directory / filename).write_bytes(archive.read(filename))
        output = directory / "municipio-mmd-2023.geojson"
        env = {**os.environ, "PROJ_NETWORK": "OFF"}
        version = subprocess.run(["ogr2ogr", "--version"], check=True,
                                 capture_output=True, text=True, timeout=10, env=env).stdout.strip()
        subprocess.run(["ogr2ogr", "-f", "GeoJSON", "-where", f"CD_MUN = '{code}'",
                        "-s_srs", "EPSG:4674", "-t_srs", "EPSG:4326", "-lco", "RFC7946=YES",
                        str(output), str(directory / f"{BASE}.shp")],
                       check=True, capture_output=True, timeout=30, env=env)
        with output.open("rb") as stream:
            payload = stream.read(MAX_BYTES + 1)
        geometry, count = parse_boundary(payload, code, code_property="CD_MUN")
    return geometry, {
        "ibge_code": code,
        "source_kind": "IBGE_MMD_ANNUAL",
        "source_edition": 2023,
        "state_code": "RN",
        "source_url": SOURCE_URL,
        "archive_sha256": ARCHIVE_SHA256,
        "payload_sha256": sha256(payload).hexdigest(),
        "payload_bytes": len(payload),
        "vertices": count,
        "source_crs": "EPSG:4674",
        "target_crs": "EPSG:4326",
        "converter": version,
        "attribution": ATTRIBUTION,
        "methodology_url": METHOD_URL,
        "structure_valid": True,
        "postgis_validated": False,
        "stored": False,
    }


def validate_annual(raw, code):
    return convert_annual(raw, code)[1]


def store_annual(dsn, report, geometry):
    """Keep the annual edition separately; no active boundary can be replaced."""
    with psycopg.connect(dsn, host="127.0.0.1", hostaddr="127.0.0.1",
                         connect_timeout=3, options="-c statement_timeout=5000 -c lock_timeout=3000") as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        allowed = conn.execute("""
            SELECT pg_has_role(current_user,'cidade360_annual_boundary_importer','MEMBER')
                AND NOT has_any_column_privilege('public.cities','INSERT,UPDATE')
                AND NOT has_table_privilege('public.cities','DELETE,TRUNCATE')
                AND NOT has_any_column_privilege('public.municipal_boundaries','INSERT,UPDATE')
                AND NOT has_table_privilege('public.municipal_boundaries','DELETE,TRUNCATE')
                AND NOT has_any_column_privilege('public.annual_municipal_boundaries','UPDATE')
                AND NOT has_table_privilege('public.annual_municipal_boundaries','DELETE,TRUNCATE')
                AND NOT has_column_privilege('public.annual_municipal_boundaries','imported_at','INSERT')
        """).fetchone()
        if not allowed or allowed[0] is not True:
            raise ValueError("Identidade inválida.")
        city = conn.execute("SELECT id,state_code FROM public.cities WHERE ibge_code=%s",
                            (report["ibge_code"],)).fetchone()
        if not city or city[1] != "RN":
            raise ValueError("Município ausente ou divergente.")
        existing = conn.execute("""
            SELECT archive_sha256,payload_sha256,converter FROM public.annual_municipal_boundaries
            WHERE city_id=%s AND source_edition=2023
        """, (city[0],)).fetchone()
        provenance = (report["archive_sha256"], report["payload_sha256"], report["converter"])
        if existing:
            if existing != provenance:
                raise ValueError("Edição existente divergente; revisão manual necessária.")
            return 0
        result = conn.execute("""
            INSERT INTO public.annual_municipal_boundaries
                (city_id,ibge_code,source_edition,archive_sha256,payload_sha256,converter,boundary)
            SELECT %s,%s,2023,%s,%s,%s,g FROM (SELECT ST_GeomFromGeoJSON(%s) AS g) x
            WHERE ST_SRID(g)=4326 AND ST_NDims(g)=2 AND ST_IsValid(g)
                AND NOT ST_IsEmpty(g) AND ST_Area(g)>0
        """, (city[0],report["ibge_code"],*provenance,json.dumps(geometry)))
        if result.rowcount != 1:
            raise ValueError("Geometria inválida.")
    return 1


def run(argv, stdin, stdout, stderr, dsn=""):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ibge-code", required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--expected-payload-sha256")
    args = parser.parse_args(argv)
    try:
        geometry, report = convert_annual(stdin.read(ARCHIVE_BYTES + 1), args.ibge_code)
        if args.apply:
            if args.expected_payload_sha256 != report["payload_sha256"]:
                raise ValueError("Hash de recorte divergente.")
            validate_local_dsn(dsn)
            report["inserted"] = store_annual(dsn, report, geometry)
            report["postgis_validated"] = True
            report["stored"] = True
    except (ValueError, OverflowError, RecursionError, OSError, subprocess.SubprocessError):
        print("ZIP, município ou conversão local inválidos; confira a origem e o GDAL.", file=stderr)
        return 2
    except psycopg.Error:
        print("Banco indisponível ou conflito; confira antes de repetir.", file=stderr)
        return 1
    print(json.dumps(report, ensure_ascii=False), file=stdout)
    return 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:], sys.stdin.buffer, sys.stdout, sys.stderr,
                 os.environ.get("CIDADE360_ANNUAL_BOUNDARY_IMPORT_DSN", "")))
