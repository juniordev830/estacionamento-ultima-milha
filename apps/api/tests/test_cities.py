import os
import unittest
from unittest.mock import patch
from uuid import UUID

from fastapi.testclient import TestClient
from psycopg import OperationalError

from cidade360.main import app
from cidade360.modules.cities.schemas import CitySummary


UNAVAILABLE = {
    "error": {
        "code": "CITY_CATALOG_UNAVAILABLE",
        "message": "Catálogo de cidades indisponível.",
    }
}


class CityCatalogTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_without_database_configuration_returns_generic_503_but_healthy(self):
        with patch.dict(os.environ, {"CIDADE360_DATABASE_DSN": ""}):
            unavailable = self.client.get("/api/v1/cities")
            self.assertEqual(unavailable.status_code, 503)
            self.assertEqual(unavailable.json(), UNAVAILABLE)
            self.assertEqual(self.client.get("/api/v1/health").status_code, 200)
            self.assertEqual(self.client.get("/api/v1/meta").status_code, 200)

    @patch("cidade360.main.list_cities")
    def test_driver_failure_hides_diagnostics(self, list_cities):
        list_cities.side_effect = OperationalError("marker-must-not-appear")
        with patch.dict(os.environ, {"CIDADE360_DATABASE_DSN": "disposable-placeholder"}):
            response = self.client.get("/api/v1/cities")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), UNAVAILABLE)

    @patch("cidade360.main.list_cities")
    def test_returns_only_city_summary_or_empty_array(self, list_cities):
        city = CitySummary(id=UUID(int=8), name="Vila Inventada", state_code="RN")
        list_cities.side_effect = [[city], []]
        with patch.dict(os.environ, {"CIDADE360_DATABASE_DSN": "disposable-placeholder"}):
            response = self.client.get("/api/v1/cities")
            empty = self.client.get("/api/v1/cities")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [{
            "id": "00000000-0000-0000-0000-000000000008",
            "name": "Vila Inventada", "state_code": "RN", "country_code": "BR",
            "ibge_code": None,
        }])
        self.assertEqual((empty.status_code, empty.json()), (200, []))
