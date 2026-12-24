"""Exercise public category/place projection under the disposable reader."""
import os
import unittest

from fastapi.testclient import TestClient
import psycopg
from psycopg.conninfo import conninfo_to_dict

from cidade360.main import app


class PlaceCatalogPostGisTest(unittest.TestCase):
    def test_public_categories_and_places(self):
        dsn = os.environ["CIDADE360_DATABASE_DSN"]
        settings = conninfo_to_dict(dsn)
        self.assertEqual((settings.get("host"), settings.get("dbname"), settings.get("user")),
                         ("127.0.0.1", "cidade360_ci", "cidade360_reader"))
        with psycopg.connect(dsn) as db:
            self.assertEqual(db.execute("""
                SELECT has_column_privilege('public.places','location','SELECT'),
                       has_column_privilege('public.places','provider_place_id','SELECT'),
                       has_table_privilege('public.places','INSERT'),
                       has_table_privilege('public.price_observations','SELECT')
            """).fetchone(), (True, False, False, False))
        seeded = os.environ["CIDADE360_TEST_CATALOG"] == "seeded"
        city = "00000000-0000-0000-0000-000000000001"
        category = "10000000-0000-0000-0000-000000000001"
        with TestClient(app) as client:
            cats = client.get("/api/v1/categories")
            self.assertEqual(cats.status_code, 200)
            self.assertEqual([r["slug"] for r in cats.json()], ["cafe","parque"] if seeded else [])
            params = {"city_id":city,"category_id":category}
            for filters, names in [
                ({}, ["Café longe","Café perto"]),
                ({"latitude":-5,"longitude":-35,"radius_m":500}, ["Café perto"]),
                ({"latitude":-5,"longitude":-35,"radius_m":50000}, ["Café perto","Café longe"]),
                ({"latitude":-5,"longitude":-35,"radius_m":50000,"limit":1,"offset":1}, ["Café longe"]),
                ({"q":"PERTO"}, ["Café perto"]),
                ({"q":"%"}, []),
            ]:
                with self.subTest(filters=filters):
                    response = client.get("/api/v1/places", params=params | filters)
                    self.assertEqual(response.status_code, 200, response.text)
                    self.assertEqual([r["name"] for r in response.json()], names if seeded else [])
                    self.assertEqual(response.headers["cache-control"], "no-store")
                    for row in response.json():
                        self.assertEqual(row["source"]["attribution"], "Apenas fixture")
                        self.assertNotIn("provider_place_id", row)
                        self.assertIn("updated_at", row)
