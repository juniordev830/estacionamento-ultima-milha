from hashlib import sha256
import json
import os
import sys
import subprocess
import unittest

import psycopg
from psycopg.conninfo import conninfo_to_dict
from fastapi.testclient import TestClient
from cidade360.main import app


class BoundaryIntegration(unittest.TestCase):
    def test_real_import_acl_and_geofence(self):
        for variable,user in (("CIDADE360_BOUNDARY_IMPORT_DSN","cidade360_boundary_importer_test"),
                              ("CIDADE360_REGISTRATION_DSN","cidade360_submitter_test"),
                              ("CIDADE360_DATABASE_DSN","cidade360_reader")):
            settings=conninfo_to_dict(os.environ[variable])
            self.assertEqual((settings["host"],settings["dbname"],settings["user"]),("127.0.0.1","cidade360_ci",user))
        def submit(code,ring,wrong_hash=False):
            raw=json.dumps({"type":"FeatureCollection","features":[{"type":"Feature","properties":{"codarea":code},
                   "geometry":{"type":"Polygon","coordinates":[ring]}}]})
            return subprocess.run([sys.executable,"-m","cidade360.import_boundary","--ibge-code",code,
                "--apply","--expected-sha256",("0"*64 if wrong_hash else sha256(raw.encode()).hexdigest()),
                "--retrieved-at","2026-01-01T00:00:00Z"],input=raw,text=True,capture_output=True,timeout=15)
        ring=[[-35,-5],[-34.9,-5],[-34.9,-4.9],[-35,-4.9],[-35,-5]]
        bow=[[-35,-5],[-34.9,-4.9],[-34.9,-5],[-35,-4.9],[-35,-5]]
        city="81000000-0000-0000-0000-000000000001"
        client=TestClient(app)
        def provenance(cid=city):
            return client.get(f"/api/v1/cities/{cid}/boundary-provenance").json()
        self.assertEqual(provenance()["status"],"UNKNOWN")
        self.assertEqual(submit("2499901",ring,True).returncode,2)
        self.assertNotEqual(submit("2499901",bow).returncode,0)
        self.assertEqual(provenance()["status"],"UNKNOWN")
        first=submit("2499901",ring)
        self.assertEqual(first.returncode,0,first.stderr)
        self.assertEqual(json.loads(first.stdout)["inserted"],1)
        before=provenance()
        self.assertEqual(before["status"],"IBGE_SIMPLIFIED")
        self.assertNotIn("boundary",before)
        self.assertEqual(json.loads(submit("2499901",ring).stdout)["inserted"],0)
        self.assertEqual(submit("2499901",ring[::-1]).returncode,2)
        self.assertEqual(provenance(),before)
        self.assertEqual(submit("2499902",ring).returncode,2)
        self.assertEqual(provenance("81000000-0000-0000-0000-000000000002")["status"],"LEGACY")
        self.assertEqual(submit("2499999",ring).returncode,2)
        for variable in ("CIDADE360_BOUNDARY_IMPORT_DSN","CIDADE360_DATABASE_DSN"):
            with psycopg.connect(os.environ[variable]) as conn:
                for sql in ("UPDATE public.cities SET boundary=NULL","DELETE FROM public.municipal_boundaries",
                            "UPDATE public.municipal_boundaries SET payload_sha256='bad'"):
                    with self.assertRaises(psycopg.errors.InsufficientPrivilege),conn.transaction():
                        conn.execute(sql)
        def place(cid,longitude,latitude):
            return subprocess.run([sys.executable,"-m","cidade360.register_place"],input=json.dumps({
                "city_id":cid,"category_id":"10000000-0000-0000-0000-000000000001",
                "source_id":"20000000-0000-0000-0000-000000000001","name":"Lugar limite fictício",
                "longitude":longitude,"latitude":latitude}),text=True,capture_output=True,timeout=15)
        inside=place(city,-34.95,-4.95)
        self.assertEqual(inside.returncode,0,inside.stderr)
        self.assertTrue(json.loads(inside.stdout)["municipal_boundary_checked"])
        self.assertEqual(place(city,-35.2,-5.2).returncode,2)
        unknown=place("81000000-0000-0000-0000-000000000003",-35.2,-5.2)
        self.assertEqual(unknown.returncode,0,unknown.stderr)
        self.assertFalse(json.loads(unknown.stdout)["municipal_boundary_checked"])
