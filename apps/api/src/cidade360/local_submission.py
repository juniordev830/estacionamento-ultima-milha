"""Shared strict input and loopback connection checks for local submission tools."""
import json

from psycopg.conninfo import conninfo_to_dict

MAX_BYTES = 16_384


def _unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Chave JSON duplicada.")
        result[key] = value
    return result


def read_submission(raw):
    if len(raw) > MAX_BYTES:
        raise ValueError("Entrada excede o limite.")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_fields)


def validate_local_dsn(dsn):
    settings = conninfo_to_dict(dsn)
    if (settings.get("host") != "127.0.0.1"
            or settings.get("hostaddr") not in (None, "127.0.0.1")
            or "service" in settings
            or not settings.get("dbname") or not settings.get("user")):
        raise ValueError("Banco local não configurado.")
    return settings
