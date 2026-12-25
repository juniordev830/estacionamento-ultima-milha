"""Disposable local PostGIS only; all geometry here is fictitious."""
import os
import unittest

import psycopg
from psycopg.conninfo import conninfo_to_dict
from cidade360.validate_annual_boundary import ARCHIVE_SHA256, store_annual

RING = [[-35,-5],[-34.9,-5],[-34.9,-4.9],[-35,-4.9],[-35,-5]]
BOW = [[-35,-5],[-34.9,-4.9],[-34.9,-5],[-35,-4.9],[-35,-5]]


def geom(ring):
    return {"type":"MultiPolygon","coordinates":[[ring]]}


def report(code, digest="1"*64):
    return {"ibge_code":code,"archive_sha256":ARCHIVE_SHA256,
            "payload_sha256":digest,"converter":"GDAL synthetic fixture"}


class AnnualIntegration(unittest.TestCase):
    def test_private_edition_topology_acl_and_non_overwrite(self):
        dsn = os.environ["CIDADE360_ANNUAL_BOUNDARY_IMPORT_DSN"]
        settings = conninfo_to_dict(dsn)
        self.assertEqual((settings["host"],settings["dbname"],settings["user"]),
                         ("127.0.0.1","cidade360_ci","cidade360_annual_importer_test"))
        self.assertEqual(store_annual(dsn, report("2499901"), geom(RING)), 1)
        self.assertEqual(store_annual(dsn, report("2499901"), geom(RING)), 0)
        with self.assertRaises(ValueError):
            store_annual(dsn, report("2499901","2"*64), geom(RING))
        # Legacy entry may have an annual archival snapshot without replacing it.
        self.assertEqual(store_annual(dsn, report("2499902"), geom(RING)), 1)
        with self.assertRaises(ValueError):
            store_annual(dsn, report("2499903"), geom(BOW))
        with self.assertRaises(ValueError):
            store_annual(dsn, report("2499999"), geom(RING))
        with psycopg.connect(dsn) as conn:
            self.assertEqual(conn.execute("SELECT count(city_id) FROM public.annual_municipal_boundaries").fetchone()[0],2)
            for sql in ("UPDATE public.annual_municipal_boundaries SET converter='bad'",
                        "DELETE FROM public.annual_municipal_boundaries",
                        "UPDATE public.cities SET boundary=NULL",
                        "DELETE FROM public.municipal_boundaries"):
                with self.assertRaises(psycopg.errors.InsufficientPrivilege),conn.transaction():
                    conn.execute(sql)
