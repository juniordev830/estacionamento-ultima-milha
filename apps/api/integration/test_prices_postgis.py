import os
import unittest
import psycopg
from psycopg.conninfo import conninfo_to_dict
from fastapi.testclient import TestClient
from cidade360.main import app

class PricesPostGisTest(unittest.TestCase):
    def test_reader_and_comparison(self):
        dsn=os.environ["CIDADE360_DATABASE_DSN"]
        settings=conninfo_to_dict(dsn)
        self.assertEqual((settings.get("host"),settings.get("dbname"),settings.get("user")),("127.0.0.1","cidade360_ci","cidade360_reader"))
        with psycopg.connect(dsn) as connection:
            self.assertEqual(connection.execute("""
                SELECT has_column_privilege('price_observations','amount','SELECT'),
                       has_column_privilege('price_observations','created_at','SELECT'),
                       has_table_privilege('price_observations','INSERT')
            """).fetchone(), (True,False,False))
        seeded=os.environ["CIDADE360_TEST_CATALOG"]=="seeded"
        params={"city_id":"00000000-0000-0000-0000-000000000001","item_key":"cafe","currency":"BRL","unit":"unidade"}
        with TestClient(app) as client:
            for extra, amounts in [({},["4.90","5.90"]),({"limit":1,"offset":1},["5.90"]),({"currency":"USD"},["0.10"]),({"unit":"litro"},["0.10"]),({"item_key":"%'"},[])]:
                with self.subTest(extra=extra):
                    result=client.get("/api/v1/prices/compare",params=params|extra)
                    self.assertEqual(result.status_code,200,result.text)
                    self.assertEqual(result.headers["cache-control"],"no-store")
                    self.assertEqual([item["amount"] for item in result.json()],amounts if seeded else [])
                    for item in result.json():
                        self.assertEqual(item["source"]["attribution"],"Apenas fixture")
                        self.assertEqual(item["verification_status"],"VERIFIED")
            for suffix,exists in [("1",True),("4",False),("5",False),("6",False)]:
                result=client.get("/api/v1/places/30000000-0000-0000-0000-00000000000"+suffix)
                self.assertEqual(result.status_code,200 if seeded and exists else 404,result.text)
