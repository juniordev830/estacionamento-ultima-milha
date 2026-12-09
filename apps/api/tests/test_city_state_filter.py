import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from cidade360.main import app


class CityStateFilterTests(unittest.TestCase):
    @patch("cidade360.main.list_cities", return_value=[])
    @patch.dict(os.environ, {"CIDADE360_DATABASE_DSN": "fixture-only"})
    def test_accepts_valid_uf_and_preserves_paging_defaults(self, list_cities):
        with TestClient(app) as client:
            for query, state, limit, offset in (
                ("state_code=rn", "RN", None, 0),
                ("state_code=Pe&offset=1", "PE", 50, 1),
                ("state_code=RN&limit=2&offset=0", "RN", 2, 0),
            ):
                with self.subTest(query=query):
                    response = client.get("/api/v1/cities?" + query)
                    self.assertEqual((response.status_code, response.json()), (200, []))
                    list_cities.assert_called_with("fixture-only", state_code=state, limit=limit, offset=offset)

    @patch("cidade360.main.list_cities")
    @patch.dict(os.environ, {"CIDADE360_DATABASE_DSN": "fixture-only"})
    def test_rejects_invalid_uf_before_reading_catalog(self, list_cities):
        with TestClient(app) as client:
            for state in ("", "ZZ", "null", " RN ", "R", "RNN"):
                with self.subTest(state=state):
                    response = client.get("/api/v1/cities", params={"state_code": state})
                    self.assertEqual(response.status_code, 422)
        list_cities.assert_not_called()
