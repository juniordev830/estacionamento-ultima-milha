import io
import json
import os
from pathlib import Path
import subprocess
import sys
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


    def test_validate_only_no_database_or_payload_echo(self):
        out, err = io.StringIO(), io.StringIO()
        with patch("cidade360.register_place.insert_pending") as insert, patch(
                "cidade360.register_place.validate_local_dsn") as validate_dsn:
            self.assertEqual(run(io.BytesIO(json.dumps(ITEM | {
                "name": "PRIVATE-FIXTURE"}).encode()), out, err, "",
                validate_only=True), 0)
            insert.assert_not_called()
            validate_dsn.assert_not_called()
        self.assertEqual(json.loads(out.getvalue()), {"valid": True})
        self.assertEqual(err.getvalue(), "")
        self.assertNotIn("PRIVATE-FIXTURE", out.getvalue())

    def test_cli_validate_and_help_without_database(self):
        env = os.environ | {"CIDADE360_REGISTRATION_DSN": "",
                            "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")}
        command = [sys.executable, "-m", "cidade360.register_place"]

        def invoke(arguments, payload):
            return subprocess.run(command + arguments, input=payload,
                                  capture_output=True, env=env, timeout=10)

        good = json.dumps(ITEM).encode()
        result = invoke(["--validate"], good)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"valid": True})
        self.assertEqual(result.stderr, b"")
        for changes in ({"address": "PRIVATE-FIXTURE"}, {"latitude": True},
                        {"name": "PRIVATE-FIXTURE\u202e"}):
            result = invoke(["--validate"], json.dumps(ITEM | changes).encode())
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, b"")
            self.assertNotIn(b"PRIVATE-FIXTURE", result.stderr)
        result = invoke(["--help"], b"")
        self.assertEqual(result.returncode, 0)
        self.assertIn(b"--validate", result.stdout)
        for options in (["--validate", "--apply"], ["--val"], ["--invalid-option"]):
            result = invoke(options, good)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, b"")

    def test_cli_rejects_options_before_reading_or_applying(self):
        from cidade360.register_place import main
        with patch("cidade360.register_place.run", return_value=0) as invoke:
            for args, preview in (([], False), (["--apply"], False),
                                  (["--validate"], True)):
                with self.subTest(args=args), patch.object(sys, "argv", ["register_place", *args]):
                    invoke.reset_mock()
                    self.assertEqual(main(), 0)
                    invoke.assert_called_once()
                    self.assertIs(invoke.call_args.kwargs["validate_only"], preview)
            for args in (["--unknown"], ["--val"], ["--validate", "--apply"], ["input.json"]):
                with self.subTest(args=args), patch.object(sys, "argv", ["register_place", *args]), patch(
                        "sys.stderr", io.StringIO()):
                    invoke.reset_mock()
                    with self.assertRaises(SystemExit) as error:
                        main()
                    self.assertEqual(error.exception.code, 2)
                    invoke.assert_not_called()
