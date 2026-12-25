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

from cidade360.import_boundary import MAX_BYTES, parse_boundary

BASE = "RN_Municipios_2023"
ARCHIVE_BYTES = 848682
ARCHIVE_SHA256 = "84e30c80f3d0638cc1cc4621e0096ed46f454f47f25b488057bd26f660c7dc46"
SOURCE_URL = ("https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/"
              "malhas_municipais/municipio_2023/UFs/RN/RN_Municipios_2023.zip")
METHOD_URL = "https://www.ibge.gov.br/biblioteca/visualizacao/livros/liv102152.pdf"
ATTRIBUTION = ("IBGE, Malha Municipal Digital 2023, Rio Grande do Norte; "
               "recorte municipal e transformação EPSG:4674 para EPSG:4326; "
               "licença compatível com CC BY 4.0, conforme nota metodológica, p. 8.")


def validate_annual(raw, code):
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
        _, count = parse_boundary(payload, code, code_property="CD_MUN")
    return {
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


def run(argv, stdin, stdout, stderr):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ibge-code", required=True)
    args = parser.parse_args(argv)
    try:
        report = validate_annual(stdin.read(ARCHIVE_BYTES + 1), args.ibge_code)
    except (ValueError, OverflowError, RecursionError, OSError, subprocess.SubprocessError):
        print("ZIP, município ou conversão local inválidos; confira a origem e o GDAL.", file=stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False), file=stdout)
    return 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:], sys.stdin.buffer, sys.stdout, sys.stderr))
