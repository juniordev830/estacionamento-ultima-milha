import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from cidade360.main import app


class CityPaginationTests(unittest.TestCase):
    @patch("cidade360.main.list_cities")
    @patch.dict(os.environ, {"CIDADE360_DATABASE_DSN": "fixture-only"})
    def test_pagination_is_opt_in_and_uses_a_bounded_default(self, list_cities):
        list_cities.return_value = []
        with TestClient(app) as client:
            for query, limit, offset in (
                ("", None, 0),
                ("?limit=2", 2, 0),
                ("?offset=3", 50, 3),
                ("?offset=0", 50, 0),
                ("?limit=100&offset=100000", 100, 100000),
            ):
                with self.subTest(query=query):
                    list_cities.reset_mock()
                    response = client.get("/api/v1/cities" + query)
                    self.assertEqual((response.status_code, response.json()), (200, []))
                    list_cities.assert_called_once_with("fixture-only", limit=limit, offset=offset)

    @patch("cidade360.main.list_cities")
    @patch.dict(os.environ, {"CIDADE360_DATABASE_DSN": "fixture-only"})
    def test_invalid_bounds_or_values_do_not_query_the_catalog(self, list_cities):
        list_cities.return_value = []
        with TestClient(app) as client:
            for query in (
                "limit=0", "limit=101", "limit=texto", "limit=1.5", "limit=",
                "offset=-1", "offset=100001", "offset=1.5", "offset=",
            ):
                with self.subTest(query=query):
                    response = client.get("/api/v1/cities?" + query)
                    self.assertEqual(response.status_code, 422)
        list_cities.assert_not_called()
