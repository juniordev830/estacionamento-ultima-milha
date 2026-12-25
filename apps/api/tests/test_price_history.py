import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from cidade360.main import app

CITY="00000000-0000-0000-0000-000000000001"
PLACE="30000000-0000-0000-0000-000000000001"

class PriceHistoryTests(unittest.TestCase):
    def test_missing_database(self):
        with patch.dict("os.environ", {"CIDADE360_DATABASE_DSN":""}), TestClient(app) as client:
            self.assertEqual(client.get("/api/v1/products",params={"city_id":CITY}).status_code,503)
            self.assertEqual(client.get(f"/api/v1/places/{PLACE}/prices",params={"item_key":"cafe","unit":"unidade","currency":"BRL"}).status_code,503)

    def test_invalid_input(self):
        with TestClient(app) as client:
            self.assertEqual(client.get("/api/v1/products",params={"city_id":CITY,"q":" "}).status_code,422)
            self.assertEqual(client.get("/api/v1/products",params={"city_id":CITY,"limit":101}).status_code,422)
            for extra in ({"currency":"br"},{"unit":" "},{"item_key":" "},{"limit":101},{"offset":100001}, {"observed_from":"1700000000"}, {"observed_from":"2026-12-24T01:00:00"}, {"observed_from":"2026-12-24T02:00:00Z","observed_before":"2026-12-24T01:00:00Z"}):
                params={"item_key":"cafe","unit":"unidade","currency":"BRL"}|extra
                result=client.get(f"/api/v1/places/{PLACE}/prices",params=params)
                self.assertEqual(result.status_code,422)
                self.assertEqual(result.headers["cache-control"],"no-store")

    def test_utc_conversion_boundaries_rejected_before_repository(self):
        with patch.dict("os.environ", {"CIDADE360_DATABASE_DSN": "local"}), \
                patch("cidade360.main.price_history", return_value=[]) as repository, TestClient(app) as client:
            endpoint = f"/api/v1/places/{PLACE}/prices"
            params = {"item_key": "cafe", "unit": "unidade", "currency": "BRL"}
            for field in ("observed_from", "observed_before"):
                for instant in ("0001-01-01T00:00:00+01:00", "9999-12-31T23:59:59-01:00"):
                    with self.subTest(field=field, instant=instant):
                        result = client.get(endpoint, params=params | {field: instant})
                        self.assertEqual(result.status_code, 422)
                        self.assertEqual(result.headers["cache-control"], "no-store")
            repository.assert_not_called()
            self.assertEqual(client.get(endpoint, params=params | {
                "observed_from": "2026-12-24T01:00:00-03:00"
            }).status_code, 200)
            self.assertEqual(repository.call_args.kwargs["observed_from"].isoformat(),
                             "2026-12-24T04:00:00+00:00")
