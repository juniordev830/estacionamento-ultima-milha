import os
import unittest
from datetime import datetime, timedelta, timezone
import psycopg
from psycopg.conninfo import conninfo_to_dict
from fastapi.testclient import TestClient
from cidade360.main import app

CITY="00000000-0000-0000-0000-000000000001"
PLACE="30000000-0000-0000-0000-000000000001"

class PriceHistoryPostGisTest(unittest.TestCase):
    def test_queries(self):
        settings=conninfo_to_dict(os.environ["CIDADE360_DATABASE_DSN"])
        self.assertEqual((settings.get("host"),settings.get("dbname"),settings.get("user")),("127.0.0.1","cidade360_ci","cidade360_reader"))
        seeded=os.environ["CIDADE360_TEST_CATALOG"]=="seeded"
        with TestClient(app) as client:
            for params, groups in [
                ({},[("cafe","BRL","litro"),("cafe","BRL","unidade"),("cafe","USD","unidade")]),
                ({"q":"CAF","currency":"BRL","unit":"unidade"},[("cafe","BRL","unidade")]),
                ({"q":"%"},[]),({"limit":1,"offset":2},[("cafe","USD","unidade")])]:
                with self.subTest(params=params):
                    result=client.get("/api/v1/products",params={"city_id":CITY}|params)
                    self.assertEqual(result.status_code,200,result.text)
                    self.assertEqual([tuple(row[key] for key in ("normalized_item_key","currency","unit")) for row in result.json()], groups if seeded else [])
            params={"item_key":"cafe","currency":"BRL","unit":"unidade"}
            for extra, amounts in [({},["5.90","1.00","2.00","3.00"]),({"limit":1,"offset":2},["2.00"]),
                    ({"observed_from":(datetime.now(timezone.utc)-timedelta(hours=3)).isoformat()},["5.90","1.00"]),
                    ({"observed_before":(datetime.now(timezone.utc)-timedelta(hours=3)).isoformat()},["2.00","3.00"])]:
                with self.subTest(extra=extra):
                    result=client.get(f"/api/v1/places/{PLACE}/prices",params=params|extra)
                    self.assertEqual(result.status_code,200,result.text)
                    self.assertEqual(result.headers["cache-control"],"no-store")
                    rows=result.json()
                    self.assertEqual([row["amount"] for row in rows], amounts if seeded else [])
                    if seeded and not extra:
                        self.assertEqual(rows[2]["source_type"],"ESTIMATED")
                        self.assertEqual(rows[3]["verification_status"],"STALE")
            hidden=client.get("/api/v1/places/30000000-0000-0000-0000-000000000004/prices",params=params)
            self.assertEqual(hidden.json(),[])
