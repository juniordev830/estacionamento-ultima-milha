from hashlib import sha256
import json
import os
import subprocess
import sys
import unittest

import psycopg
from psycopg.conninfo import conninfo_to_dict
from fastapi.testclient import TestClient
from cidade360.main import app


class PublicPlaceIntegration(unittest.TestCase):
    def test_atomic_import_review_and_provenance(self):
        for key,user in (("CIDADE360_PUBLIC_PLACE_IMPORT_DSN","cidade360_public_place_importer_test"),
                         ("CIDADE360_TEST_REVIEWER_DSN","cidade360_reviewer_test"),
                         ("CIDADE360_DATABASE_DSN","cidade360_reader")):
            options=conninfo_to_dict(os.environ[key])
            self.assertEqual((options["host"],options["dbname"],options["user"]),("127.0.0.1","cidade360_ci",user))
        writer=os.environ["CIDADE360_PUBLIC_PLACE_IMPORT_DSN"]
        reviewer=os.environ["CIDADE360_TEST_REVIEWER_DSN"]
        reader=os.environ["CIDADE360_DATABASE_DSN"]
        city="81000000-0000-0000-0000-000000000001"
        record={"provider_id":"fixture-institution-a","category_slug":"equipamentos-publicos-fixture",
                "name":"Unidade pública fictícia A","latitude":-4.95,"longitude":-34.95,"kind":"PUBLIC_INSTITUTION"}
        item={"source_id":"82000000-0000-0000-0000-000000000002","ibge_code":"2499901",
              "dataset_url":"https://example.invalid/dataset","license_url":"https://example.invalid/license",
              "dataset_version":"fixture-v1","upstream_sha256":"a"*64,"retrieved_at":"2026-01-01T00:00:00Z",
              "records":[record]}
        def submit(change=None,wrong_hash=False):
            raw=json.dumps(item|(change or {}))
            return subprocess.run([sys.executable,"-m","cidade360.import_public_places","--apply",
                "--expected-sha256",("0"*64 if wrong_hash else sha256(raw.encode()).hexdigest())],
                input=raw,text=True,capture_output=True,timeout=15)
        def ledger():
            with psycopg.connect(reviewer) as conn:
                return conn.execute("SELECT place_id,provider_id,record_sha256 FROM public.public_place_imports ORDER BY provider_id").fetchall()
        self.assertEqual(ledger(),[])
        for invalid in ({"source_id":"82000000-0000-0000-0000-000000000003"},
                        {"license_url":"https://example.invalid/other"},{"ibge_code":"2499903"},
                        {"records":[record,record|{"provider_id":"fixture-outside","longitude":-35.3}]}):
            self.assertEqual(submit(invalid).returncode,2)
            self.assertEqual(ledger(),[])
        self.assertEqual(submit(wrong_hash=True).returncode,2)
        result=submit()
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)["inserted"],1)
        old=ledger()
        place_id=str(old[0][0])
        self.assertEqual(json.loads(submit().stdout)["preserved"],1)
        self.assertEqual(submit({"records":[record|{"name":"Mudança fictícia"}]}).returncode,2)
        self.assertEqual(ledger(),old)
        # A valid row must survive a later rejected out-of-bound batch.
        outside = record|{"provider_id":"fixture-outside-later","longitude":-35.3}
        self.assertEqual(submit({"records":[record,outside]}).returncode,2)
        self.assertEqual(ledger(),old)
        client=TestClient(app)
        path=f"/api/v1/places/{place_id}"
        self.assertEqual(client.get(path).status_code,404)
        self.assertEqual(client.get(path+"/import-provenance").status_code,404)
        listed = client.get("/api/v1/places",params={"city_id":city,
            "category_id":"82000000-0000-0000-0000-000000000001"})
        self.assertEqual(listed.status_code,200)
        self.assertEqual(listed.json(),[])
        with psycopg.connect(writer) as conn:
            for statement in ("UPDATE public.places SET status='ACTIVE'",
                              "INSERT INTO public.places(status) VALUES('ACTIVE')",
                              "DELETE FROM public.public_place_imports",
                              "UPDATE public.public_place_imports SET dataset_version='fake'"):
                with self.assertRaises(psycopg.errors.InsufficientPrivilege),conn.transaction():
                    conn.execute(statement)
        with psycopg.connect(reviewer) as conn:
            conn.execute("UPDATE public.places SET status='ACTIVE',last_verified_at=now() WHERE id=%s",(place_id,))
        self.assertEqual(client.get(path).status_code,200)
        result=client.get(path+"/import-provenance")
        self.assertEqual(result.status_code,200)
        p=result.json()
        self.assertEqual(p["dataset_version"],"fixture-v1")
        self.assertEqual(p["upstream_sha256"],"a"*64)
        self.assertEqual(p["license_url"],item["license_url"])
        self.assertNotIn("provider_id",p)
        self.assertNotIn("record_sha256",p)
        self.assertEqual(client.get("/api/v1/places",params={"city_id":city,
            "category_id":"82000000-0000-0000-0000-000000000001"}).json()[0]["id"],place_id)
        with psycopg.connect(reader) as conn:
            with self.assertRaises(psycopg.errors.InsufficientPrivilege),conn.transaction():
                conn.execute("SELECT provider_id FROM public.public_place_imports")
        self.assertEqual(ledger(),old)
