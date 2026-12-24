import os
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from cidade360.main import app

CITY = "00000000-0000-0000-0000-000000000001"
CATEGORY = "00000000-0000-0000-0000-000000000002"

class PlaceTests(unittest.TestCase):
    @patch.dict(os.environ, {"CIDADE360_DATABASE_DSN": "fixture-only"})
    def test_filters_and_validation(self):
        with TestClient(app) as client:
            for params in ({}, {"city_id": CITY, "latitude": 0},
                           {"city_id": CITY, "latitude": 91, "longitude": 0, "radius_m": 10},
                           {"city_id": CITY, "latitude": "NaN", "longitude": 0, "radius_m": 10},
                           {"city_id": CITY,"latitude": 0,"longitude": 0,"radius_m": 0},
                           {"city_id": CITY, "limit": 101}, {"city_id": CITY, "q": " "}):
                result = client.get("/api/v1/places", params=params)
                self.assertEqual(result.status_code, 422)
                self.assertEqual(result.headers["cache-control"], "no-store")
            with patch("cidade360.main.list_places", return_value=[]) as read:
                result = client.get("/api/v1/places", params={"city_id": CITY,"category_id": CATEGORY,
                    "latitude": 0,"longitude": 0,"radius_m": 100,"q": " Café ","limit": 5,"offset": 2})
                self.assertEqual((result.status_code, result.json()), (200, []))
                self.assertEqual(read.call_args.kwargs["q"], "Café")
                self.assertEqual(read.call_args.kwargs["radius_m"], 100)
    @patch.dict(os.environ, {"CIDADE360_DATABASE_DSN": ""})
    def test_unavailable(self):
        with TestClient(app) as client:
            for path in ("/api/v1/categories", "/api/v1/places?city_id="+CITY):
                result = client.get(path)
                self.assertEqual(result.status_code, 503)
                self.assertEqual(result.json()["error"]["code"], "PLACE_CATALOG_UNAVAILABLE")
                if "/places?" in path:
                    self.assertEqual(result.headers["cache-control"], "no-store")
