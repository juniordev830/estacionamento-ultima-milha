"""Run only with the disposable PostGIS fixture and its restricted reader role."""

import os
import unittest

from fastapi.testclient import TestClient
import psycopg
from psycopg.conninfo import conninfo_to_dict

from cidade360.main import app


EXPECTED = [
    {
        "id": "00000000-0000-0000-0000-000000000004", "name": "Serra Fictícia",
        "state_code": "PE", "country_code": "BR", "ibge_code": "9900004",
    },
    {
        "id": "00000000-0000-0000-0000-000000000001", "name": "Lagoa Fictícia",
        "state_code": "RN", "country_code": "BR", "ibge_code": None,
    },
    {
        "id": "00000000-0000-0000-0000-000000000002", "name": "Lagoa Fictícia",
        "state_code": "RN", "country_code": "BR", "ibge_code": None,
    },
    {
        "id": "00000000-0000-0000-0000-000000000003", "name": "Vila Fictícia",
        "state_code": "RN", "country_code": "BR", "ibge_code": None,
    },
]


class CityCatalogPostGisTest(unittest.TestCase):
    def test_http_catalog_and_readonly_role(self):
        dsn = os.environ["CIDADE360_DATABASE_DSN"]
        settings = conninfo_to_dict(dsn)
        # Fail before opening a connection unless the dedicated disposable reader is configured.
        self.assertEqual(set(settings), {"host", "port", "dbname", "user", "password"})
        self.assertEqual(settings.get("host"), "127.0.0.1")
        self.assertEqual(settings.get("dbname"), "cidade360_ci")
        self.assertEqual(settings.get("user"), "cidade360_reader")
        with psycopg.connect(dsn, connect_timeout=3) as connection:
            row = connection.execute("""
                SELECT current_user, current_database(),
                       has_column_privilege('public.cities', 'name', 'SELECT'),
                       has_column_privilege('public.cities', 'boundary', 'SELECT'),
                       has_table_privilege('public.cities', 'INSERT'),
                       has_table_privilege('public.places', 'SELECT')
            """).fetchone()
            self.assertEqual(row, ("cidade360_reader", "cidade360_ci", True, False, False, False))
        phase = os.environ["CIDADE360_TEST_CATALOG"]
        expected_by_phase = {"empty": [], "seeded": EXPECTED}
        with TestClient(app) as client:
            ready = client.get("/api/v1/ready")
            self.assertEqual((ready.status_code, ready.json()), (200, {"status": "ready", "service": "cidade-360-api"}))
            catalog = client.get("/api/v1/cities")
            self.assertEqual(catalog.status_code, 200)
            expected = expected_by_phase[phase]
            self.assertEqual(catalog.json(), expected)
            for query, page in (
                ("limit=2", expected[:2]),
                ("limit=2&offset=2", expected[2:4]),
                ("limit=2&offset=4", []),
                ("offset=1", expected[1:]),
            ):
                with self.subTest(phase=phase, query=query):
                    result = client.get("/api/v1/cities?" + query)
                    self.assertEqual((result.status_code, result.json()), (200, page))
            rn = [city for city in expected if city["state_code"] == "RN"]
            for query, page in (
                ("state_code=rn", rn),
                ("state_code=RN&limit=2", rn[:2]),
                ("state_code=RN&limit=2&offset=1", rn[1:3]),
                ("state_code=RN&offset=2", rn[2:]),
                ("state_code=SP", []),
            ):
                with self.subTest(phase=phase, query=query):
                    response = client.get("/api/v1/cities?" + query)
                    self.assertEqual((response.status_code, response.json()), (200, page))
            lagoa = [city for city in expected if city["name"] == "Lagoa Fictícia"]
            for params, page in (
                ({"q": "LAGOA"}, lagoa),
                ({"q": "agoa", "state_code": "RN", "limit": 1, "offset": 1}, lagoa[1:2]),
                ({"q": "Lagoa", "state_code": "PE"}, []),
                ({"q": "%"}, []),
            ):
                with self.subTest(phase=phase, params=params):
                    response = client.get("/api/v1/cities", params=params)
                    self.assertEqual((response.status_code, response.json()), (200, page))
            code_city = [city for city in expected if city["ibge_code"] == "9900004"]
            for params, page in (
                ({"ibge_code": "9900004"}, code_city),
                ({"ibge_code": "9900004", "state_code": "PE", "q": "Serra", "limit": 1}, code_city),
                ({"ibge_code": "9900004", "state_code": "RN"}, []),
                ({"ibge_code": "9900004", "offset": 1}, []),
                ({"ibge_code": "0000000"}, []),
            ):
                with self.subTest(phase=phase, params=params):
                    response = client.get("/api/v1/cities", params=params)
                    self.assertEqual((response.status_code, response.json()), (200, page))
            self.assertEqual(client.get("/api/v1/cities?ibge_code=990000").status_code, 422)
            self.assertEqual(client.get("/api/v1/cities?limit=0").status_code, 422)
            known = client.get(f"/api/v1/cities/{EXPECTED[0]['id']}")
            absent = client.get("/api/v1/cities/00000000-0000-0000-0000-000000000099")
            invalid = client.get("/api/v1/cities/nao-e-uuid")
            self.assertEqual(absent.status_code, 404)
            self.assertEqual(absent.json()["error"]["code"], "CITY_NOT_FOUND")
            self.assertEqual(invalid.status_code, 422)
            if phase == "seeded":
                self.assertEqual((known.status_code, known.json()), (200, EXPECTED[0]))
            else:
                self.assertEqual((known.status_code, known.json()), (404, absent.json()))
            self.assertEqual(client.get("/api/v1/health").status_code, 200)
