import unittest
from contextlib import ExitStack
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


    @patch.dict("os.environ", {"CIDADE360_DATABASE_DSN": "fixture-only"})
    def test_unsupported_query_names_are_rejected_without_catalog_access(self):
        marker = "fictional-private-marker"
        required = {"city_id": CITY}
        item = {"item_key": "item", "unit": "un", "currency": "BRL"}
        cases = [
            ("/api/v1/health", {}),
            ("/api/v1/meta", {}),
            ("/api/v1/ready", {}),
            ("/api/v1/cities", {"state_cod": "RN"}),
            ("/api/v1/cities/" + CITY, {"cityId": CITY}),
            ("/api/v1/cities/" + CITY + "/provenance", {}),
            ("/api/v1/cities/" + CITY + "/boundary-provenance", {}),
            ("/api/v1/categories", {"q": "Fixture"}),
            ("/api/v1/places", {**required, "category": CITY}),
            ("/api/v1/places/" + CITY, {}),
            ("/api/v1/places/" + CITY + "/import-provenance", {}),
            ("/api/v1/products", {**required, "item_key": "item"}),
            ("/api/v1/prices/compare", {**required, **item, "state_code": "RN"}),
            ("/api/v1/product-masters", {**required}),
            ("/api/v1/product-masters/" + CITY + "/prices", {**required, "currency": "BRL"}),
            ("/api/v1/places/" + CITY + "/prices", item),
        ]
        repositories = (
            "list_cities", "get_city", "get_city_provenance", "get_boundary_provenance",
            "list_categories", "list_places", "get_place", "get_place_import_provenance",
            "list_products", "compare_prices", "list_product_masters",
            "compare_product_master", "price_history",
        )
        with ExitStack() as stack:
            client = stack.enter_context(TestClient(app))
            readers = [stack.enter_context(patch("cidade360.main." + name, return_value=None if name.startswith("get_") else []))
                       for name in repositories]
            for path, params in cases:
                with self.subTest(path=path):
                    response = client.get(path, params={**params, marker: marker})
                    self.assertEqual(response.status_code, 422)
                    self.assertEqual(response.headers["cache-control"], "no-store")
                    self.assertNotIn(marker, response.text)
                    self.assertEqual(response.json()["detail"], "Parâmetro de consulta não reconhecido.")
            for reader in readers:
                reader.assert_not_called()

    @patch.dict("os.environ", {"CIDADE360_DATABASE_DSN": "fixture-only"})
    def test_single_mistyped_filter_is_not_silently_ignored(self):
        with TestClient(app) as client, patch("cidade360.main.list_cities", return_value=[]) as cities:
            response = client.get("/api/v1/cities", params={"state_cod": "RN"})
            self.assertEqual(response.status_code, 422)
            cities.assert_not_called()
            valid = client.get("/api/v1/cities", params={"state_code": "rn", "limit": 2})
            self.assertEqual(valid.status_code, 200)
            cities.assert_called_once_with("fixture-only", limit=2, offset=0, state_code="RN")
