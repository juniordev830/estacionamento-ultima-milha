import os
import unittest
from unittest.mock import patch
from psycopg import OperationalError

from fastapi.testclient import TestClient

from cidade360.main import app


class ApiFoundationTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_health_endpoint_reports_service_status(self):
        response = self.client.get("/api/v1/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"status": "ok", "service": "cidade-360-api"},
        )

    @patch("cidade360.main.list_cities")
    def test_readiness_requires_catalog_configuration(self, reader):
        with patch.dict(os.environ, {"CIDADE360_DATABASE_DSN": ""}):
            response = self.client.get("/api/v1/ready")
            self.assertEqual(self.client.get("/api/v1/health").status_code, 200)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"]["code"], "CITY_CATALOG_UNAVAILABLE")
        reader.assert_not_called()

    @patch("cidade360.main.list_cities")
    def test_readiness_checks_catalog_even_when_empty(self, reader):
        reader.return_value = []
        with patch.dict(os.environ, {"CIDADE360_DATABASE_DSN": "disposable-placeholder"}):
            response = self.client.get("/api/v1/ready")
        self.assertEqual((response.status_code, response.json()), (200, {"status": "ready", "service": "cidade-360-api"}))
        reader.assert_called_once_with("disposable-placeholder", limit=1, offset=0)

    @patch("cidade360.main.list_cities")
    def test_readiness_does_not_expose_database_diagnostics(self, reader):
        reader.side_effect = OperationalError("fictional private marker")
        with patch.dict(os.environ, {"CIDADE360_DATABASE_DSN": "disposable-placeholder"}):
            response = self.client.get("/api/v1/ready")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"]["code"], "CITY_CATALOG_UNAVAILABLE")
        self.assertNotIn("marker", response.text)

    def test_metadata_endpoint_exposes_product_and_api_version(self):
        response = self.client.get("/api/v1/meta")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["product"], "Cidade 360")
        self.assertEqual(response.json()["api_version"], "v1")
        self.assertIn("version", response.json())


if __name__ == "__main__":
    unittest.main()
