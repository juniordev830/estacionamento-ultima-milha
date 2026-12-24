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
