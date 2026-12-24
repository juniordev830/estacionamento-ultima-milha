"""CLI process, independently constrained reviewer, real API/PostGIS."""
from datetime import datetime, timedelta, timezone
import json
import os
import subprocess
import sys
import unittest

import psycopg
from psycopg.conninfo import conninfo_to_dict
from fastapi.testclient import TestClient
from cidade360.main import app


class ProductMasterIntegration(unittest.TestCase):
    def test_reviewed_exact_equivalence(self):
        variables = {"CIDADE360_PRODUCT_REGISTRATION_DSN":"cidade360_product_submitter_test",
                     "CIDADE360_TEST_PRODUCT_REVIEWER_DSN":"cidade360_product_reviewer_test",
                     "CIDADE360_DATABASE_DSN":"cidade360_reader"}
        for variable, user in variables.items():
            settings = conninfo_to_dict(os.environ[variable])
            self.assertEqual((settings["host"], settings["dbname"], settings["user"]),
                             ("127.0.0.1", "cidade360_ci", user))
        writer = os.environ["CIDADE360_PRODUCT_REGISTRATION_DSN"]
        reviewer = os.environ["CIDADE360_TEST_PRODUCT_REVIEWER_DSN"]
        reader = os.environ["CIDADE360_DATABASE_DSN"]
        city = "71000000-0000-0000-0000-000000000001"
        def invoke(kind, payload):
            return subprocess.run([sys.executable,"-m","cidade360.provision_products",kind,"--apply"],
                                  input=json.dumps(payload), text=True, capture_output=True, timeout=15)
        product = dict(product_key="cafe-ficticio-200ml", name="Café fictício",
                       variant="200 mL sem adicionais", unit="unidade",
                       category_id="71000000-0000-0000-0000-000000000002")
        result = invoke("product", product)
        self.assertEqual(result.returncode, 0, result.stderr)
        master = json.loads(result.stdout)
        self.assertEqual(master["status"], "PENDING_REVIEW")
        product_id = master["id"]
        client = TestClient(app)
        def masters():
            response = client.get("/api/v1/product-masters")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["cache-control"], "no-store")
            return response.json()
        def compare(currency="BRL"):
            response = client.get(f"/api/v1/product-masters/{product_id}/prices",
                                  params={"city_id": city,"currency": currency})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["cache-control"],"no-store")
            return response.json()
        self.assertEqual(masters(), [])
        self.assertEqual(compare(), [])
        self.assertEqual(json.loads(invoke("product", product).stdout)["inserted"], 0)
        self.assertEqual(invoke("product",dict(product, variant="300 mL")).returncode, 2)
        with psycopg.connect(writer) as conn:
            for statement in ("UPDATE public.product_masters SET is_active=true",
                              "DELETE FROM public.product_masters",
                              "INSERT INTO public.product_masters(is_active) VALUES (true)",
                              "SELECT review_basis FROM public.product_masters",
                              "UPDATE public.product_equivalences SET is_active=true"):
                with self.assertRaises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                    conn.execute(statement)
        with psycopg.connect(reviewer) as conn:
            for statement in ("UPDATE public.product_masters SET name='Outro'",
                              "UPDATE public.product_equivalences SET item_key='outro'",
                              "DELETE FROM public.product_masters",
                              "INSERT INTO public.product_masters(id) VALUES (gen_random_uuid())"):
                with self.assertRaises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                    conn.execute(statement)
            with self.assertRaises(psycopg.errors.CheckViolation), conn.transaction():
                conn.execute("UPDATE public.product_masters SET is_active=true WHERE id=%s",(product_id,))
            conn.execute("""UPDATE public.product_masters SET is_active=true,
                          reviewed_at=now(),review_basis='Fixture conferida' WHERE id=%s""",(product_id,))
        self.assertEqual(len(masters()),1)
        self.assertEqual(masters()[0]["variant"], "200 mL sem adicionais")
        self.assertNotIn("review_basis",masters()[0])
        first = dict(product_id=product_id,source_id="72000000-0000-0000-0000-000000000003",
                     item_key="cafe",unit="unidade",
                     observed_from=(datetime.now(timezone.utc)-timedelta(hours=4)).isoformat())
        second = dict(first,source_id="72000000-0000-0000-0000-000000000001",item_key="cafe-a",
                      observed_from=(datetime.now(timezone.utc)-timedelta(hours=1)).isoformat())
        self.assertEqual(invoke("equivalence",dict(first,unit="litro")).returncode,2)
        self.assertEqual(invoke("equivalence",dict(first,source_id="72000000-0000-0000-0000-000000000004")).returncode,2)
        self.assertEqual(compare(),[])
        for item, expected_before in ((first,[]),(second,["4.90","5.90"])):
            submitted = invoke("equivalence", item)
            self.assertEqual(submitted.returncode,0,submitted.stderr)
            alias = json.loads(submitted.stdout)
            self.assertEqual(alias["status"],"PENDING_REVIEW")
            self.assertEqual([r["amount"] for r in compare()],expected_before)
            self.assertEqual(json.loads(invoke("equivalence",item).stdout)["inserted"],0)
            self.assertEqual(invoke("equivalence",dict(item,observed_from="2025-01-01T00:00:00Z")).returncode,2)
            with psycopg.connect(reviewer) as conn:
                conn.execute("""UPDATE public.product_equivalences SET is_active=true,
                              reviewed_at=now(),review_basis='Fixture conferida' WHERE id=%s""",(alias["id"],))
        rows = compare()
        self.assertEqual([r["amount"] for r in rows],["4.90","5.10"])
        self.assertEqual([r["normalized_item_key"] for r in rows],["cafe","cafe-a"])
        self.assertEqual([r["amount"] for r in compare("USD")],["0.10"])
        self.assertEqual(client.get("/api/v1/prices/compare",params={"city_id":city,
                         "item_key":"cafe","unit":"unidade","currency":"BRL"}).json()[0]["amount"],"4.90")
        with psycopg.connect(reader) as conn:
            with self.assertRaises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                conn.execute("UPDATE public.product_masters SET is_active=false")
            with self.assertRaises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                conn.execute("SELECT review_basis FROM public.product_equivalences")
        with psycopg.connect(reviewer) as conn:
            conn.execute("UPDATE public.product_equivalences SET is_active=false WHERE source_id=%s",
                         (second["source_id"],))
        self.assertEqual([r["amount"] for r in compare()],["4.90","5.90"])
        with psycopg.connect(reviewer) as conn:
            conn.execute("UPDATE public.product_masters SET is_active=false WHERE id=%s",(product_id,))
        self.assertEqual(masters(),[])
        self.assertEqual(compare(),[])
