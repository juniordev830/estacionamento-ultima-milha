import io
import json
import unittest
from unittest.mock import patch

from cidade360.register_place import run

ITEM = dict(city_id="00000000-0000-0000-0000-000000000001",
            category_id="10000000-0000-0000-0000-000000000001",
            source_id="20000000-0000-0000-0000-000000000001",
            name="Local fictício", latitude=-5, longitude=-35)


class RegistrationTests(unittest.TestCase):
    def call(self, payload, dsn="host=127.0.0.1 dbname=local user=registrar"):
        out, err = io.StringIO(), io.StringIO()
        with patch("cidade360.register_place.insert_pending", return_value={"status": "PENDING"}) as insert:
            code = run(io.BytesIO(payload), out, err, dsn)
        return code, out.getvalue(), err.getvalue(), insert

    def test_valid_request(self):
        code, out, err, insert = self.call(json.dumps(ITEM).encode())
        self.assertEqual((code, json.loads(out), err), (0, {"status": "PENDING"}, ""))
        insert.assert_called_once()

    def test_reject_before_database_connection_without_echo(self):
        bad_inputs = [
            b'{}', b'{"name":"private\\u0000"}', b'{"name":"x","name":"y"}',
            b'x' * 16385, b'\xff',
        ]
        for patch_fields in ({"latitude": True}, {"latitude": 91}, {"longitude": "35"},
                             {"longitude": float("inf")}, {"source_id": None},
                             {"name": "secret\u202e"}, {"name": "  "},
                             {"status": "ACTIVE"}, {"address": "residence"}):
            bad_inputs.append(json.dumps(ITEM | patch_fields).encode())
        for payload in bad_inputs:
            with self.subTest(payload_size=len(payload)):
                code, out, err, insert = self.call(payload)
                self.assertEqual(code, 2)
                self.assertEqual(out, "")
                self.assertNotIn("secret", err)
                self.assertNotIn("private", err)
                insert.assert_not_called()

    def test_refuse_nonlocal_or_unconfigured_database(self):
        for dsn in ("", "host=example.com dbname=local user=registrar",
                    "host=127.0.0.1 hostaddr=10.0.0.1 dbname=local user=registrar",
                    "service=staging host=127.0.0.1 dbname=local user=registrar",
                    "host=127.0.0.1 dbname=local"):
            code, out, err, insert = self.call(json.dumps(ITEM).encode(), dsn)
            self.assertEqual(code, 2)
            self.assertEqual(out, "")
            insert.assert_not_called()
