"""Local CLI, actual database ACLs and publication visibility with fixtures."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
import os
import subprocess
import sys
import unittest
from uuid import UUID

import psycopg
from psycopg.conninfo import conninfo_to_dict
from fastapi.testclient import TestClient
from cidade360.main import app

CITY = "00000000-0000-0000-0000-000000000001"
PLACE = "30000000-0000-0000-0000-000000000001"
SOURCE = "20000000-0000-0000-0000-000000000001"


class PriceRegistrationPostgisTest(unittest.TestCase):
    def test_append_and_independent_review(self):
        reader = os.environ["CIDADE360_DATABASE_DSN"]
        writer = os.environ["CIDADE360_PRICE_REGISTRATION_DSN"]
        reviewer = os.environ["CIDADE360_TEST_PRICE_REVIEWER_DSN"]
        for dsn, user in ((reader, "cidade360_reader"), (writer, "cidade360_price_writer_test"),
                          (reviewer, "cidade360_price_reviewer_test")):
            settings = conninfo_to_dict(dsn)
            self.assertEqual((settings.get("host"), settings.get("dbname"), settings.get("user")),
                             ("127.0.0.1", "cidade360_ci", user))
        now = datetime.now(timezone.utc)
        item = dict(place_id=PLACE, source_id=SOURCE, item_name="Item fictício",
                    normalized_item_key="item-500g", unit="pacote", currency="BRL",
                    amount="12.34", observed_at=(now-timedelta(minutes=1)).isoformat(),
                    valid_until=(now+timedelta(hours=1)).isoformat())

        def call(changes=None, dsn=writer):
            return subprocess.run([sys.executable, "-m", "cidade360.register_price"],
                                  input=json.dumps(item | (changes or {})), text=True,
                                  capture_output=True, timeout=10, env=os.environ | {
                                      "CIDADE360_PRICE_REGISTRATION_DSN": dsn})

        def snapshot():
            with psycopg.connect(reader) as conn:
                return conn.execute("SELECT id,amount,verification_status,observed_at "
                                    "FROM public.price_observations ORDER BY id").fetchall()

        before = snapshot()
        for changes in ({"place_id": "33333333-3333-3333-3333-333333333333"},
                        {"place_id": "30000000-0000-0000-0000-000000000004"},
                        {"place_id": "30000000-0000-0000-0000-000000000005"},
                        {"place_id": "30000000-0000-0000-0000-000000000006"},
                        {"source_id": "20000000-0000-0000-0000-000000000002"},
                        {"amount": "12.345"}, {"observed_at": item["valid_until"]}):
            with self.subTest(changes=changes):
                self.assertEqual(call(changes).returncode, 2)
                self.assertEqual(snapshot(), before)
        self.assertEqual(call(dsn=reader).returncode, 2)
        self.assertEqual(call(dsn=reviewer).returncode, 2)
        self.assertEqual(snapshot(), before)

        first = call()
        self.assertEqual(first.returncode, 0, first.stderr)
        second = call({"normalized_item_key": "cafe", "unit": "unidade",
                       "amount": "0.05", "item_name": "Café fictício"})
        self.assertEqual(second.returncode, 0, second.stderr)
        new_ids = {UUID(json.loads(first.stdout)["id"]), UUID(json.loads(second.stdout)["id"])}
        after = snapshot()
        self.assertEqual(len(after), len(before)+2)
        self.assertEqual([row for row in after if row[0] not in new_ids], before)
        self.assertEqual({row[1] for row in after if row[0] in new_ids}, {Decimal("12.34"), Decimal("0.05")})
        self.assertEqual({row[2] for row in after if row[0] in new_ids}, {"PENDING"})
        history = f"/api/v1/places/{PLACE}/prices"
        item_params = {"item_key": "item-500g", "unit": "pacote", "currency": "BRL"}
        cafe_params = {"item_key": "cafe", "unit": "unidade", "currency": "BRL"}
        compare = "/api/v1/prices/compare"
        with TestClient(app) as client:
            self.assertEqual(client.get(history, params=item_params).json(), [])
            self.assertEqual(client.get("/api/v1/products", params={"city_id": CITY, "q": "item-500g"}).json(), [])
            self.assertEqual(client.get(compare, params=cafe_params | {"city_id": CITY}).json()[0]["amount"], "4.90")

        for dsn, query in (
            (reader, "INSERT INTO public.price_observations (id) VALUES (gen_random_uuid())"),
            (writer, "SELECT amount FROM public.price_observations"),
            (writer, "DELETE FROM public.price_observations"),
            (writer, "UPDATE public.price_observations SET amount=0.01"),
            (writer, "UPDATE public.price_observations SET verification_status='VERIFIED'"),
            (writer, "INSERT INTO public.price_observations (verification_status) VALUES ('VERIFIED')"),
        ):
            with self.subTest(query=query), self.assertRaises(psycopg.errors.InsufficientPrivilege):
                with psycopg.connect(dsn) as conn:
                    conn.execute(query)
        self.assertEqual(snapshot(), after)

        # Independent reviewer explicitly validates the two fictitious observations.
        with psycopg.connect(reviewer) as conn:
            for row_id in new_ids:
                result = conn.execute("UPDATE public.price_observations SET verification_status='VERIFIED' "
                                      "WHERE id=%s AND verification_status='PENDING'", (row_id,))
                self.assertEqual(result.rowcount, 1)
        with TestClient(app) as client:
            rows = client.get(history, params=item_params).json()
            self.assertEqual((rows[0]["amount"], rows[0]["source"]["name"]), ("12.34", "Fonte teste"))
            products = client.get("/api/v1/products", params={"city_id": CITY, "q": "item-500g"}).json()
            self.assertEqual([row["normalized_item_key"] for row in products], ["item-500g"])
            self.assertEqual(client.get(compare, params=cafe_params | {"city_id": CITY}).json()[0]["amount"], "0.05")
            self.assertEqual(client.get(history, params=cafe_params).json()[0]["amount"], "0.05")
            self.assertIn("5.90", [row["amount"] for row in client.get(history, params=cafe_params).json()])
        final = snapshot()
        self.assertEqual([row for row in final if row[0] not in new_ids], before)
