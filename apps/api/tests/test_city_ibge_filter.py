import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from cidade360.main import app


class CityIbgeFilterTests(unittest.TestCase):
    @patch("cidade360.main.list_cities", return_value=[])
    @patch.dict(os.environ, {"CIDADE360_DATABASE_DSN": "fixture-only"})
    def test_exact_code_combines_with_existing_filters(self, list_cities):
        with TestClient(app) as client:
            response = client.get("/api/v1/cities", params={
                "ibge_code": "0123456", "q": "Serra", "state_code": "pe",
                "limit": 1, "offset": 0,
            })
        self.assertEqual((response.status_code, response.json()), (200, []))
        list_cities.assert_called_once_with(
            "fixture-only", limit=1, offset=0, state_code="PE",
            name_query="Serra", ibge_code="0123456",
        )

    @patch("cidade360.main.list_cities")
    @patch.dict(os.environ, {"CIDADE360_DATABASE_DSN": "fixture-only"})
    def test_rejects_invalid_code_before_query(self, list_cities):
        with TestClient(app) as client:
            for invalid in ("", "123456", "12345678", "１２３４５６７", " 1234567", "1234567\n", "123a567"):
                with self.subTest(invalid=invalid):
                    response = client.get("/api/v1/cities", params={"ibge_code": invalid})
                    self.assertEqual(response.status_code, 422)
        list_cities.assert_not_called()
