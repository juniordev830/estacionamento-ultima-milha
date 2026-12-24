import io
import json
import unittest
from datetime import datetime, timezone
from hashlib import sha256
from unittest.mock import patch
from cidade360.import_ibge import parse_snapshot, run


def municipality(code=2408102, name="Município fictício", uf_id=24, uf="RN"):
    state = {"id": uf_id, "sigla": uf}
    return {"id": code, "nome": name, "microrregiao": {"mesorregiao": {"UF": state}},
            "regiao-imediata": {"regiao-intermediaria": {"UF": state}}}


def payload(*records):
    return json.dumps(records, ensure_ascii=False).encode()


class IbgeImportTests(unittest.TestCase):
    def test_both_region_paths_and_null_legacy(self):
        record = municipality()
        migrated = municipality(5101837, "Outro fictício", 51, "MT")
        migrated["microrregiao"] = None
        raw = payload(record, migrated)
        rows = parse_snapshot(raw)
        self.assertEqual([(r.code,r.name,r.uf) for r in rows],
                         [("2408102","Município fictício","RN"),("5101837","Outro fictício","MT")])
        self.assertEqual(parse_snapshot(payload(migrated,record)), rows)

    def test_invalid_snapshot(self):
        conflicting = municipality()
        conflicting["microrregiao"] = {"mesorregiao":{"UF":{"id":25,"sigla":"PB"}}}
        malformed = municipality()
        malformed["microrregiao"] = {"mesorregiao":{}}
        absent = municipality()
        absent["microrregiao"] = absent["regiao-imediata"] = None
        invalid = [b"[]", b"{}", b"[1]", b"\xff", b"x" * 8000001,
                   b'[{"id":2408102,"id":2408103}]', payload(municipality(),municipality()),
                   payload(conflicting), payload(absent), payload(malformed),
                   payload(municipality() | {"ignored": float("nan")})]
        for changes in ({"code": True},{"code":"2408102"},{"code":123456},
                        {"uf":"rn"},{"uf":"PB"},{"uf_id":25},{"name":"secret\u202e"},
                        {"name":" "},{"name":" A"},{"name":"x"*121}):
            invalid.append(payload(municipality(**changes)))
        for raw in invalid:
            with self.subTest(size=len(raw)):
                with self.assertRaises((ValueError, RecursionError)):
                    parse_snapshot(raw)

    def test_validate_is_offline_and_apply_requires_exact_digest_and_local_dsn(self):
        raw = payload(municipality())
        stamp = "2026-01-01T00:00:00Z"
        for args, expected in (
            (["--validate"],0),
            (["--apply","--retrieved-at",stamp,"--expected-sha256","0"*64],2),
            (["--apply","--retrieved-at","2999-01-01T00:00:00Z","--expected-sha256",sha256(raw).hexdigest()],2),
            (["--apply","--retrieved-at",stamp,"--expected-sha256",sha256(raw).hexdigest()],0),
        ):
            out, err = io.StringIO(),io.StringIO()
            with patch("cidade360.import_ibge.import_snapshot",return_value={"inserted":1,"preserved":0}) as importer:
                self.assertEqual(run(args, io.BytesIO(raw),out,err,"host=127.0.0.1 dbname=local user=importer"),expected)
                if args[0] == "--apply" and expected == 0:
                    importer.assert_called_once()
                else:
                    importer.assert_not_called()
        out, err = io.StringIO(),io.StringIO()
        with patch("cidade360.import_ibge.import_snapshot") as importer:
            self.assertEqual(run(["--apply","--retrieved-at",stamp,"--expected-sha256",sha256(raw).hexdigest()],io.BytesIO(raw),out,err,"host=external.example dbname=local user=importer"),2)
            importer.assert_not_called()
