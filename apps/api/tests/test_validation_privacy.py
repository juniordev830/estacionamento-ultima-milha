import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from cidade360.main import app

CITY = "00000000-0000-0000-0000-000000000001"


class ValidationPrivacyTests(unittest.TestCase):
    def test_validation_never_echoes_invalid_query_or_path_values(self):
        marker = "fictional-private-marker"
        requests = [
            ("/api/v1/places", {"city_id": CITY, "latitude": marker, "longitude": 0, "radius_m": 10}, ["query", "latitude"]),
            ("/api/v1/places", {"city_id": CITY, "latitude": 100.123456, "longitude": 0, "radius_m": 10}, ["query", "latitude"]),
            ("/api/v1/cities", {"q": marker * 10}, ["query", "q"]),
            ("/api/v1/cities/" + marker, {}, ["path", "cityId"]),
            ("/api/v1/places/" + CITY + "/prices", {"item_key": "item", "unit": "un", "currency": "BRL", "observed_from": marker}, ["query", "observed_from"]),
        ]
        with TestClient(app) as client, patch("cidade360.main.list_places") as places:
            for path, params, location in requests:
                with self.subTest(location=location, path=path):
                    response = client.get(path, params=params)
                    self.assertEqual(response.status_code, 422)
                    self.assertEqual(response.headers["cache-control"], "no-store")
                    self.assertNotIn(marker, response.text)
                    self.assertNotIn("100.123456", response.text)
                    details = response.json()["detail"]
                    self.assertIn(location, [error["loc"] for error in details])
                    self.assertTrue(all(set(error) == {"loc", "type", "msg"} for error in details))
            places.assert_not_called()

    @patch.dict("os.environ", {"CIDADE360_DATABASE_DSN": "fixture-only"})
    def test_repeated_scalar_queries_are_rejected_without_catalog_access(self):
        marker = "fictional-private-marker"
        cases = [
            ("/api/v1/cities", [("q", marker), ("q", "Fixture")]),
            ("/api/v1/cities", [("limit", "2"), ("limit", "2")]),
            ("/api/v1/categories", [("offset", "bad"), ("offset", "0")]),
            ("/api/v1/products", [("city_id", marker), ("city_id", CITY)]),
            ("/api/v1/product-masters", [(marker, "a"), (marker, "b")]),
        ]
        with (
            TestClient(app) as client,
            patch("cidade360.main.list_cities", return_value=[]) as cities,
            patch("cidade360.main.list_categories", return_value=[]) as categories,
            patch("cidade360.main.list_products", return_value=[]) as products,
            patch("cidade360.main.list_product_masters", return_value=[]) as masters,
        ):
            for path, params in cases:
                with self.subTest(path=path):
                    response = client.get(path, params=params)
                    self.assertEqual(response.status_code, 422)
                    self.assertEqual(response.headers["cache-control"], "no-store")
                    self.assertNotIn(marker, response.text)
                    self.assertEqual(response.json()["detail"], "Parâmetro de consulta repetido.")
            for repo in (cities, categories, products, masters):
                repo.assert_not_called()
