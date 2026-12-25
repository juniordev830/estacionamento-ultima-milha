"""Disposable PostGIS integration through the actual administrative CLI."""
import json
import os
import subprocess
import sys
import unittest
from uuid import UUID

import psycopg
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from fastapi.testclient import TestClient
from cidade360.main import app

CITY = "00000000-0000-0000-0000-000000000001"
ITEM = dict(city_id=CITY, category_id="10000000-0000-0000-0000-000000000001",
            source_id="20000000-0000-0000-0000-000000000001",
            name="Cadastro fictício", latitude=-5, longitude=-35)


class RegistrationPostgisTest(unittest.TestCase):
    def test_misconfigured_submitter_roles_fail_before_inserting(self):
        reader = os.environ["CIDADE360_DATABASE_DSN"]
        writer = os.environ["CIDADE360_REGISTRATION_DSN"]
        settings = conninfo_to_dict(writer)
        self.assertEqual((settings.get("host"), settings.get("dbname"), settings.get("user")),
                         ("127.0.0.1", "cidade360_ci", "cidade360_submitter_test"))
        with psycopg.connect(reader) as conn:
            before = conn.execute("SELECT count(id) FROM public.places").fetchone()[0]
        for extra in ("read", "insert", "truncate"):
            with self.subTest(extra=extra):
                dsn = make_conninfo(writer, user=f"cidade360_submitter_extra_{extra}_test")
                result = subprocess.run([sys.executable, "-m", "cidade360.register_place"],
                                        input=json.dumps(ITEM), text=True, capture_output=True,
                                        env={**os.environ, "CIDADE360_REGISTRATION_DSN": dsn}, timeout=10)
                self.assertEqual(result.returncode, 2, result.stdout)
                self.assertEqual(result.stdout, "")
                self.assertNotIn(ITEM["name"], result.stderr)
                with psycopg.connect(reader) as conn:
                    self.assertEqual(conn.execute("SELECT count(id) FROM public.places").fetchone()[0], before)

    def test_real_cli_and_privilege_boundary(self):
        reader = os.environ["CIDADE360_DATABASE_DSN"]
        writer = os.environ["CIDADE360_REGISTRATION_DSN"]
        reviewer = os.environ["CIDADE360_TEST_REVIEWER_DSN"]
        for dsn, user in ((reader, "cidade360_reader"), (writer, "cidade360_submitter_test"),
                          (reviewer, "cidade360_reviewer_test")):
            settings = conninfo_to_dict(dsn)
            self.assertEqual((settings.get("host"), settings.get("dbname"), settings.get("user")),
                             ("127.0.0.1", "cidade360_ci", user))

        def call(**changes):
            return subprocess.run([sys.executable, "-m", "cidade360.register_place"],
                                  input=json.dumps(ITEM | changes), text=True, capture_output=True,
                                  timeout=10)

        def count():
            with psycopg.connect(reader) as conn:
                return conn.execute("SELECT count(id) FROM public.places").fetchone()[0]

        before = count()
        for changes in ({"longitude": -34}, {"city_id": "33333333-3333-3333-3333-333333333333"},
                        {"category_id": "10000000-0000-0000-0000-000000000003"},
                        {"source_id": "20000000-0000-0000-0000-000000000002"}):
            with self.subTest(changes=changes):
                result = call(**changes)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(count(), before)
        checked = call()
        self.assertEqual(checked.returncode, 0, checked.stderr)
        first = json.loads(checked.stdout)
        self.assertEqual((first["status"], first["municipal_boundary_checked"]), ("PENDING", True))
        unchecked = call(city_id="00000000-0000-0000-0000-000000000002")
        self.assertEqual(unchecked.returncode, 0, unchecked.stderr)
        second = json.loads(unchecked.stdout)
        self.assertFalse(second["municipal_boundary_checked"])
        self.assertEqual(count(), before + 2)

        with psycopg.connect(reader) as conn:
            row = conn.execute("SELECT status, name, ST_X(location::geometry), ST_Y(location::geometry), "
                               "last_verified_at FROM public.places WHERE id=%s", (UUID(first["id"]),)).fetchone()
            self.assertEqual(row, ("PENDING", ITEM["name"], -35.0, -5.0, None))

        with TestClient(app) as client:
            self.assertEqual(client.get("/api/v1/places/" + first["id"]).status_code, 404)
            self.assertEqual(client.get("/api/v1/places", params={"city_id": CITY, "q": ITEM["name"]}).json(), [])

        # Validate actual database ACLs without the application's read-only wrapper.
        for dsn, query in (
            (reader, "INSERT INTO public.places (id) VALUES (gen_random_uuid())"),
            (reader, "UPDATE public.places SET status='ACTIVE'"),
            (writer, "UPDATE public.places SET status='ACTIVE'"),
            (writer, "DELETE FROM public.places"),
            (writer, "SELECT name FROM public.places"),
            (writer, "INSERT INTO public.places (status) VALUES ('ACTIVE')"),
        ):
            with self.subTest(query=query), self.assertRaises(psycopg.errors.InsufficientPrivilege):
                with psycopg.connect(dsn) as conn:
                    conn.execute(query)
        self.assertEqual(count(), before + 2)

        # An independent reviewer (fixture-only identity) explicitly confirms
        # a public place. Submission did not and cannot do this itself.
        with psycopg.connect(reviewer) as conn:
            updated = conn.execute("UPDATE public.places SET status='ACTIVE', "
                                   "last_verified_at=now(), updated_at=now() "
                                   "WHERE id=%s AND status='PENDING'", (UUID(first["id"]),))
            self.assertEqual(updated.rowcount, 1)
        with TestClient(app) as client:
            detail = client.get("/api/v1/places/" + first["id"])
            self.assertEqual(detail.status_code, 200)
            self.assertEqual(detail.json()["name"], ITEM["name"])
            self.assertIsNotNone(detail.json()["last_verified_at"])
            self.assertEqual(detail.json()["source"]["name"], "Fonte teste")
            self.assertEqual(client.get("/api/v1/places/" + second["id"]).status_code, 404)
