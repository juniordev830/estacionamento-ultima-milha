import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from cidade360.main import app

ID="30000000-0000-0000-0000-000000000001"

class PriceQueryTests(unittest.TestCase):
    def test_missing_database(self):
        with patch.dict("os.environ", {"CIDADE360_DATABASE_DSN":""}), TestClient(app) as client:
            self.assertEqual(client.get(f"/api/v1/places/{ID}").status_code,503)
            self.assertEqual(client.get("/api/v1/prices/compare",params={"city_id":ID,"item_key":"cafe","unit":"unidade","currency":"BRL"}).status_code,503)

    def test_invalid_input(self):
        with TestClient(app) as client:
            for params in [{"city_id":ID,"item_key":"cafe","unit":"u","currency":"br"},
                           {"city_id":ID,"item_key":" ","unit":"u","currency":"BRL"},
                           {"city_id":ID,"item_key":"cafe","unit":" ","currency":"BRL"},
                           {"city_id":ID,"item_key":"cafe","unit":"u","currency":"BRL","limit":101}]:
                self.assertEqual(client.get("/api/v1/prices/compare",params=params).status_code,422)
            self.assertEqual(client.get("/api/v1/places/not-a-uuid").status_code,422)
