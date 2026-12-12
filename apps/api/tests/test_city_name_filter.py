import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from cidade360.main import app


class CityNameFilterTests(unittest.TestCase):
    @patch("cidade360.main.list_cities", return_value=[])
    @patch.dict(os.environ, {"CIDADE360_DATABASE_DSN": "fixture-only"})
    def test_name_filter_combines_with_state_and_pagination(self, list_cities):
        with TestClient(app) as client:
            response = client.get("/api/v1/cities", params={
                "q": "  Natal ", "state_code": "rn", "limit": 2, "offset": 1,
            })
        self.assertEqual((response.status_code, response.json()), (200, []))
        list_cities.assert_called_once_with(
            "fixture-only", limit=2, offset=1, state_code="RN", name_query="Natal",
        )

    @patch("cidade360.main.list_cities")
    @patch.dict(os.environ, {"CIDADE360_DATABASE_DSN": "fixture-only"})
    def test_rejects_empty_and_oversized_searches_before_querying(self, list_cities):
        with TestClient(app) as client:
            for invalid in ("", "   ", "x" * 101, "a\0b"):
                with self.subTest(invalid=invalid):
                    response = client.get("/api/v1/cities", params={"q": invalid})
                    self.assertEqual(response.status_code, 422)
        list_cities.assert_not_called()
