import os
import unittest
from unittest.mock import patch
from uuid import UUID

from fastapi.testclient import TestClient
from psycopg import OperationalError

from cidade360.main import app
from cidade360.modules.cities.schemas import CitySummary


CITY_ID = UUID(int=4)
ROUTE = f"/api/v1/cities/{CITY_ID}"
NOT_FOUND = {"error": {"code": "CITY_NOT_FOUND", "message": "Cidade não encontrada."}}
UNAVAILABLE = {"error": {
    "code": "CITY_CATALOG_UNAVAILABLE", "message": "Catálogo de cidades indisponível.",
}}


class CityDetailTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    @patch("cidade360.main.get_city")
    @patch.dict(os.environ, {"CIDADE360_DATABASE_DSN": "fixture-only"})
    def test_known_city_projects_summary_for_the_parsed_uuid(self, get_city):
        get_city.return_value = CitySummary(id=CITY_ID, name="Vila Fictícia", state_code="RN")
        response = self.client.get(ROUTE)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "id": str(CITY_ID), "name": "Vila Fictícia", "state_code": "RN",
            "country_code": "BR", "ibge_code": None,
        })
        get_city.assert_called_once_with("fixture-only", CITY_ID)

    @patch("cidade360.main.get_city")
    @patch.dict(os.environ, {"CIDADE360_DATABASE_DSN": "fixture-only"})
    def test_unknown_uuid_and_invalid_path_are_distinct(self, get_city):
        get_city.return_value = None
        missing = self.client.get(ROUTE)
        self.assertEqual((missing.status_code, missing.json()), (404, NOT_FOUND))
        get_city.reset_mock()
        invalid = self.client.get("/api/v1/cities/nao-e-uuid")
        self.assertEqual(invalid.status_code, 422)
        self.assertEqual(invalid.json()["detail"][0]["loc"], ["path", "cityId"])
        get_city.assert_not_called()

    @patch("cidade360.main.get_city")
    def test_missing_or_unavailable_catalog_and_liveness(self, get_city):
        with patch.dict(os.environ, {"CIDADE360_DATABASE_DSN": ""}):
            response = self.client.get(ROUTE)
        self.assertEqual((response.status_code, response.json()), (503, UNAVAILABLE))
        get_city.assert_not_called()
        get_city.side_effect = OperationalError("private-diagnostic-marker")
        with patch.dict(os.environ, {"CIDADE360_DATABASE_DSN": "fixture-only"}):
            response = self.client.get(ROUTE)
        self.assertEqual((response.status_code, response.json()), (503, UNAVAILABLE))
        self.assertEqual(self.client.get("/api/v1/health").status_code, 200)
