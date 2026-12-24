"""Actual source review and taxonomy provisioning against a disposable DB."""
from datetime import datetime,timedelta,timezone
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
from cidade360.provision_catalog import PILOT_CATEGORIES


class CatalogProvisionPostgisTest(unittest.TestCase):
    def test_catalog_and_independent_review(self):
        variables={"CIDADE360_TAXONOMY_DSN":"cidade360_taxonomy_test",
                   "CIDADE360_TEST_TAXONOMY_FAIL_DSN":"cidade360_taxonomy_fail_test",
                   "CIDADE360_SOURCE_REGISTRATION_DSN":"cidade360_source_submitter_test",
                   "CIDADE360_TEST_CATALOG_REVIEWER_DSN":"cidade360_catalog_reviewer_test",
                   "CIDADE360_TEST_CATALOG_AUDITOR_DSN":"cidade360_catalog_auditor_test",
                   "CIDADE360_DATABASE_DSN":"cidade360_reader",
                   "CIDADE360_REGISTRATION_DSN":"cidade360_submitter_test",
                   "CIDADE360_TEST_REVIEWER_DSN":"cidade360_reviewer_test",
                   "CIDADE360_PRICE_REGISTRATION_DSN":"cidade360_price_writer_test",
                   "CIDADE360_TEST_PRICE_REVIEWER_DSN":"cidade360_price_reviewer_test"}
        dsns={key:os.environ[key] for key in variables}
        for key,user in variables.items():
            settings=conninfo_to_dict(dsns[key])
            self.assertEqual((settings.get("host"),settings.get("dbname"),settings.get("user")),
                             ("127.0.0.1","cidade360_ci",user))
        taxonomy=dsns["CIDADE360_TAXONOMY_DSN"]
        source=dsns["CIDADE360_SOURCE_REGISTRATION_DSN"]
        reviewer=dsns["CIDADE360_TEST_CATALOG_REVIEWER_DSN"]
        auditor=dsns["CIDADE360_TEST_CATALOG_AUDITOR_DSN"]
        reader=dsns["CIDADE360_DATABASE_DSN"]

        def invoke(module,args,payload=None,env_overrides=None):
            return subprocess.run([sys.executable,"-m","cidade360."+module,*args],
                                  input=json.dumps(payload) if payload else "",text=True,capture_output=True,
                                  timeout=15,env=os.environ | (env_overrides or {}))

        def tax(dsn=taxonomy):
            return invoke("provision_catalog",["--pilot-categories","--apply"],
                          env_overrides={"CIDADE360_TAXONOMY_DSN":dsn})

        def snapshot():
            with psycopg.connect(auditor) as conn:
                categories=conn.execute("SELECT * FROM public.categories ORDER BY id").fetchall()
                sources=conn.execute("SELECT * FROM public.data_sources ORDER BY id").fetchall()
            return categories,sources

        before=snapshot()
        failed=tax(dsns["CIDADE360_TEST_TAXONOMY_FAIL_DSN"])
        self.assertEqual(failed.returncode,1)
        self.assertNotIn("Fictitious",failed.stderr)
        self.assertEqual(snapshot(),before)
        self.assertEqual(tax(source).returncode,2)
        self.assertEqual(snapshot(),before)
        first=tax()
        self.assertEqual(first.returncode,0,first.stderr)
        report=json.loads(first.stdout)
        ids=report["categories"]
        self.assertEqual((report["inserted"],report["preserved"]),(len(PILOT_CATEGORIES)-1,1))
        self.assertEqual(ids["alimentacao"],"93000000-0000-0000-0000-000000000001")
        after=snapshot()
        with psycopg.connect(auditor) as conn:
            actual={slug:(str(row_id),str(parent_id) if parent_id else None)
                    for row_id,slug,parent_id in conn.execute("SELECT id,slug,parent_id FROM public.categories")}
        for category in PILOT_CATEGORIES:
            self.assertEqual(actual[category.slug],(ids[category.slug],ids.get(category.parent_slug)))
        second=tax()
        self.assertEqual(second.returncode,0,second.stderr)
        self.assertEqual(json.loads(second.stdout)["inserted"],0)
        self.assertEqual(json.loads(second.stdout)["categories"],ids)
        self.assertEqual(snapshot(),after)
        # Existing manual edit is not overwritten by re-provisioning.
        with psycopg.connect(reviewer) as conn:
            conn.execute("UPDATE public.categories SET description='Edição fictícia' WHERE slug='lazer-parques'")
        changed=snapshot()
        self.assertEqual(tax().returncode,2)
        self.assertEqual(snapshot(),changed)

        item={"registry_key":"fonte-piloto-ficticia","name":"Fonte piloto fictícia",
              "source_type":"MANUAL","base_url":None,"attribution":"Fixture local",
              "license_url":None,"terms_url":"https://example.invalid/terms"}

        def submit(changes=None,dsn=source):
            return invoke("provision_catalog",["--source","--apply"],item | (changes or {}),
                          {"CIDADE360_SOURCE_REGISTRATION_DSN":dsn})

        self.assertEqual(submit(dsn=taxonomy).returncode,2)
        self.assertEqual(submit({"registry_key":"legada","name":"Fonte teste"}).returncode,2)
        self.assertEqual(snapshot(),changed)
        result=submit()
        self.assertEqual(result.returncode,0,result.stderr)
        details=json.loads(result.stdout)
        source_id=details["id"]
        self.assertEqual((details["inserted"],details["status"]),(1,"PENDING_REVIEW"))
        with psycopg.connect(auditor) as conn:
            row=conn.execute("SELECT is_active,reviewed_at,review_basis,license_url,terms_url FROM public.data_sources WHERE id=%s",
                             (UUID(source_id),)).fetchone()
            self.assertEqual(row,(False,None,None,None,item["terms_url"]))
        source_snapshot=snapshot()
        repeat=submit()
        self.assertEqual(repeat.returncode,0,repeat.stderr)
        self.assertEqual((json.loads(repeat.stdout)["id"],json.loads(repeat.stdout)["inserted"]),(source_id,0))
        self.assertEqual(snapshot(),source_snapshot)
        self.assertEqual(submit({"attribution":"Divergência fictícia"}).returncode,2)
        self.assertEqual(snapshot(),source_snapshot)

        for dsn,query in (
            (taxonomy,"UPDATE categories SET name='changed'"),(taxonomy,"DELETE FROM categories"),
            (taxonomy,"INSERT INTO categories(is_active) VALUES(false)"),
            (taxonomy,"INSERT INTO data_sources(id) VALUES(gen_random_uuid())"),
            (source,"INSERT INTO categories(id) VALUES(gen_random_uuid())"),
            (source,"UPDATE data_sources SET is_active=true"),
            (source,"INSERT INTO data_sources(is_active) VALUES(true)"),
            (source,"INSERT INTO data_sources(reviewed_at) VALUES(now())"),
            (source,"SELECT review_basis FROM data_sources"),
            (source,"DELETE FROM data_sources"),
            (reader,"INSERT INTO data_sources(id) VALUES(gen_random_uuid())"),
        ):
            with self.subTest(query=query),self.assertRaises(psycopg.errors.InsufficientPrivilege):
                with psycopg.connect(dsn) as conn:
                    conn.execute(query)
        self.assertEqual(snapshot(),source_snapshot)
        with self.assertRaises(psycopg.errors.CheckViolation):
            with psycopg.connect(reviewer) as conn:
                conn.execute("UPDATE data_sources SET is_active=true WHERE id=%s",(UUID(source_id),))
        self.assertEqual(snapshot(),source_snapshot)

        city="00000000-0000-0000-0000-000000000001"
        place={"city_id":city,"category_id":ids["alimentacao-cafeterias"],"source_id":source_id,
               "name":"Lugar piloto fictício","latitude":-5,"longitude":-35}
        self.assertEqual(invoke("register_place",[],place).returncode,2)
        with psycopg.connect(reviewer) as conn:
            conn.execute("UPDATE public.data_sources SET is_active=true,reviewed_at=now(),"
                         "review_basis='Apenas revisão de fixture, sem licença real' WHERE id=%s",
                         (UUID(source_id),))
        active=submit()
        self.assertEqual((json.loads(active.stdout)["status"],json.loads(active.stdout)["inserted"]),("ACTIVE",0))
        candidate=invoke("register_place",[],place)
        self.assertEqual(candidate.returncode,0,candidate.stderr)
        place_id=json.loads(candidate.stdout)["id"]
        with TestClient(app) as client:
            categories=client.get("/api/v1/categories",params={"limit":100}).json()
            by_slug={category["slug"]:category for category in categories}
            self.assertEqual(by_slug["alimentacao-cafeterias"]["parent_id"],ids["alimentacao"])
            self.assertEqual(client.get("/api/v1/places/"+place_id).status_code,404)
        with psycopg.connect(dsns["CIDADE360_TEST_REVIEWER_DSN"]) as conn:
            conn.execute("UPDATE places SET status='ACTIVE',last_verified_at=now(),updated_at=now() "
                         "WHERE id=%s AND status='PENDING'",(UUID(place_id),))

        now=datetime.now(timezone.utc)
        price={"place_id":place_id,"source_id":source_id,"item_name":"Produto piloto fictício",
               "normalized_item_key":"produto-piloto","currency":"BRL","unit":"unidade","amount":"12.34",
               "observed_at":(now-timedelta(minutes=1)).isoformat(),"valid_until":(now+timedelta(days=1)).isoformat()}
        price_result=invoke("register_price",[],price)
        self.assertEqual(price_result.returncode,0,price_result.stderr)
        price_id=json.loads(price_result.stdout)["id"]
        params={"item_key":"produto-piloto","currency":"BRL","unit":"unidade"}
        with TestClient(app) as client:
            place_result=client.get("/api/v1/places/"+place_id).json()
            self.assertEqual(place_result["source"]["name"],item["name"])
            self.assertIsNone(place_result["source"]["license_url"])
            self.assertEqual(place_result["source"]["terms_url"],item["terms_url"])
            self.assertNotIn("review_basis",place_result["source"])
            self.assertEqual(client.get("/api/v1/places/"+place_id+"/prices",params=params).json(),[])
        with psycopg.connect(dsns["CIDADE360_TEST_PRICE_REVIEWER_DSN"]) as conn:
            conn.execute("UPDATE price_observations SET verification_status='VERIFIED' WHERE id=%s",(UUID(price_id),))
        with TestClient(app) as client:
            result=client.get("/api/v1/prices/compare",params=params | {"city_id":city}).json()
            self.assertEqual((result[0]["amount"],result[0]["source"]["id"]),("12.34",source_id))
