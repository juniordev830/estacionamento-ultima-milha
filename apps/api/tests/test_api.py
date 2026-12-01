import unittest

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

    def test_metadata_endpoint_exposes_product_and_api_version(self):
        response = self.client.get("/api/v1/meta")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["product"], "Cidade 360")
        self.assertEqual(response.json()["api_version"], "v1")
        self.assertIn("version", response.json())


if __name__ == "__main__":
    unittest.main()
