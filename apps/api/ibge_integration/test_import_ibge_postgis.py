"""CLI import and public provenance, restricted identities and actual rollback."""
import json
import os
import subprocess
import sys
import unittest
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from psycopg.conninfo import conninfo_to_dict
import psycopg
from fastapi.testclient import TestClient
from cidade360.main import app


def record(code, name, uf_id=24, uf="RN"):
    state = {"id": uf_id,"sigla": uf}
    return {"id":code,"nome":name,"microrregiao":None,
            "regiao-imediata":{"regiao-intermediaria":{"UF":state}}}


class IbgePostgisTest(unittest.TestCase):
    def test_idempotent_import_provenance_and_rollback(self):
        reader = os.environ["CIDADE360_DATABASE_DSN"]
        importer = os.environ["CIDADE360_IBGE_IMPORT_DSN"]
        auditor = os.environ["CIDADE360_TEST_IBGE_AUDITOR_DSN"]
        for dsn,user in ((reader,"cidade360_reader"),(importer,"cidade360_ibge_importer_test"),
                         (auditor,"cidade360_ibge_auditor_test")):
            cfg = conninfo_to_dict(dsn)
            self.assertEqual((cfg.get("host"),cfg.get("dbname"),cfg.get("user")),
                             ("127.0.0.1","cidade360_ci",user))
        retrieved = (datetime.now(timezone.utc)-timedelta(minutes=1)).isoformat()
        rows = [record(2400001,"Municipio preexistente fictício"),
                record(2400002,"Município novo fictício"),
                record(1100001,"Outro município fictício",11,"RO")]

        def call(records, dsn=importer, *, pretty=False):
            raw = json.dumps(records,ensure_ascii=False,indent=2 if pretty else None).encode()
            digest = sha256(raw).hexdigest()
            result = subprocess.run([sys.executable,"-m","cidade360.import_ibge","--apply",
                                     "--expected-sha256",digest,"--retrieved-at",retrieved],
                                    input=raw,capture_output=True,timeout=20,
                                    env=os.environ | {"CIDADE360_IBGE_IMPORT_DSN":dsn})
            return result,digest

        def snapshot():
            with psycopg.connect(auditor) as conn:
                cities = conn.execute("SELECT id,ibge_code,name,state_code,timezone,ST_AsText(boundary),"
                                      "created_at,updated_at,ibge_import_id FROM public.cities ORDER BY id").fetchall()
                batches = conn.execute("SELECT id,payload_sha256,record_count,retrieved_at,source_url "
                                       "FROM public.ibge_municipal_imports ORDER BY id").fetchall()
            return cities,batches

        original = snapshot()
        result,digest = call(rows)
        self.assertEqual(result.returncode,0,result.stderr)
        summary = json.loads(result.stdout)
        self.assertEqual((summary["inserted"],summary["preserved"]),(2,1))
        after = snapshot()
        self.assertEqual(len(after[0]),len(original[0])+2)
        self.assertEqual(len(after[1]),len(original[1])+1)
        old_ids={city[0] for city in original[0]}
        self.assertEqual([city for city in after[0] if city[0] in old_ids],original[0])
        new = [city for city in after[0] if city[0] not in old_ids]
        self.assertTrue(all(city[4] is None and city[5] is None and str(city[8])==summary["import_id"] for city in new))

        second,_ = call(rows)
        self.assertEqual(second.returncode,0,second.stderr)
        second_summary=json.loads(second.stdout)
        self.assertEqual((second_summary["inserted"],second_summary["preserved"],second_summary["import_id"]),
                         (0,3,summary["import_id"]))
        self.assertEqual(snapshot(),after)

        # A different byte representation gets its own audit row, not new cities
        # or rewritten provenance of an existing city.
        third,_ = call(rows,pretty=True)
        self.assertEqual(third.returncode,0,third.stderr)
        self.assertEqual(json.loads(third.stdout)["inserted"],0)
        baseline=snapshot()
        self.assertEqual(baseline[0],after[0])
        self.assertEqual(len(baseline[1]),len(after[1])+1)

        for changes in ([record(2400001,"Nome divergente"),record(2400003,"Novo")],
                        [record(2400004,"sem código fictício")]):
            self.assertEqual(call(changes)[0].returncode,2)
            self.assertEqual(snapshot(),baseline)
        self.assertEqual(call(rows,dsn=reader)[0].returncode,2)
        self.assertEqual(snapshot(),baseline)
        # Trigger rejects the second sorted city after the first and audit insert.
        failed,_=call([record(2400008,"Antes da falha"),record(2400009,"Falha fictícia")])
        self.assertEqual(failed.returncode,1)
        self.assertNotIn(b"Fictitious",failed.stderr)
        self.assertEqual(snapshot(),baseline)

        for dsn,query in (
            (importer,"UPDATE cities SET name='changed'"),
            (importer,"DELETE FROM cities"),
            (importer,"INSERT INTO cities(boundary) VALUES(NULL)"),
            (importer,"UPDATE ibge_municipal_imports SET source_url='other'"),
            (importer,"INSERT INTO ibge_municipal_imports(source_url) VALUES('other')"),
            (reader,"INSERT INTO ibge_municipal_imports(id) VALUES(gen_random_uuid())"),
            (reader,"ALTER TABLE public.cities ADD COLUMN invalid_test_only text"),
            (reader,"CREATE TABLE public.invalid_test_only(id int)"),
        ):
            with self.subTest(query=query),self.assertRaises(psycopg.errors.InsufficientPrivilege):
                with psycopg.connect(dsn) as conn:
                    conn.execute(query)
        self.assertEqual(snapshot(),baseline)

        with TestClient(app) as client:
            city=client.get("/api/v1/cities",params={"ibge_code":"2400002"}).json()[0]
            origin=client.get(f"/api/v1/cities/{city['id']}/provenance")
            self.assertEqual(origin.status_code,200)
            self.assertEqual(origin.json()["payload_sha256"],digest)
            self.assertEqual(origin.json()["record_count"],3)
            self.assertEqual(origin.json()["source_url"],"https://servicodados.ibge.gov.br/api/v1/localidades/municipios")
            old=client.get("/api/v1/cities",params={"ibge_code":"2400001"}).json()[0]
            self.assertIsNone(client.get(f"/api/v1/cities/{old['id']}/provenance").json()["source_url"])
            self.assertEqual(client.get("/api/v1/cities/33333333-3333-3333-3333-333333333333/provenance").status_code,404)
