import io
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

from cidade360.register_price import main, run


def entry():
    now = datetime.now(timezone.utc)
    return dict(place_id="30000000-0000-0000-0000-000000000001",
                source_id="20000000-0000-0000-0000-000000000001",
                item_name="Café fictício", normalized_item_key="cafe-500g",
                amount="12.30", currency="BRL", unit="pacote de 500 g",
                observed_at=(now-timedelta(days=1)).isoformat(),
                valid_until=(now+timedelta(days=1)).isoformat())


class PriceRegistrationTests(unittest.TestCase):
    def call(self, payload, dsn="host=127.0.0.1 dbname=local user=registrar"):
        out, err = io.StringIO(), io.StringIO()
        with patch("cidade360.register_price.insert_pending", return_value={"status": "PENDING"}) as insert:
            code = run(io.BytesIO(payload), out, err, dsn)
        return code, out.getvalue(), err.getvalue(), insert

    def test_decimal_and_exact_keys(self):
        for amount in ("0.01", "12.30", "9999999999.99"):
            code, out, err, insert = self.call(json.dumps(entry() | {"amount": amount}).encode())
            self.assertEqual((code, json.loads(out), err), (0, {"status": "PENDING"}, ""))
            item = insert.call_args.args[1]
            self.assertEqual(item.amount.as_tuple(), Decimal(amount).as_tuple())
            self.assertEqual((item.normalized_item_key, item.unit, item.currency),
                             ("cafe-500g", "pacote de 500 g", "BRL"))

    def test_invalid_inputs_no_connection_or_echo(self):
        item = entry()
        bad = [b'{}', b'{"amount":"secret","amount":"1"}', b'x'*16385, b'\xff']
        for changes in (
            {"amount": 12.3}, {"amount": 12}, {"amount": True}, {"amount": "0"},
            {"amount": "-1"}, {"amount": "1.001"}, {"amount": "10000000000.00"},
            {"amount": "1e2"}, {"amount": "NaN"}, {"amount": " 1.00"},
            {"normalized_item_key": "Café"}, {"normalized_item_key": " café "},
            {"normalized_item_key": ""}, {"unit": " "}, {"unit": " unidade "},
            {"unit": "unidade\n"}, {"currency": "brl"}, {"currency": "BR"},
            {"currency": 123}, {"item_name": "secret\u202e"},
            {"observed_at": 1700000000}, {"observed_at": "2025-01-01T00:00"},
            {"observed_at": "2025-02-30T00:00:00Z"},
            {"observed_at": (datetime.now(timezone.utc)+timedelta(hours=1)).isoformat()},
            {"valid_until": item["observed_at"]}, {"valid_until": "2025-01-01"},
            {"verification_status": "VERIFIED"}, {"source_id": None},
        ):
            bad.append(json.dumps(item | changes).encode())
        for payload in bad:
            code, out, err, insert = self.call(payload)
            self.assertEqual(code, 2)
            self.assertEqual(out, "")
            self.assertNotIn("secret", err)
            insert.assert_not_called()
        missing = item.copy()
        del missing["currency"]
        self.assertEqual(self.call(json.dumps(missing).encode())[0], 2)

    def test_none_valid_until_and_local_dsn(self):
        item = entry()
        item.pop("valid_until")
        result = self.call(json.dumps(item).encode())
        self.assertEqual(result[0], 0)
        self.assertIsNone(result[3].call_args.args[1].valid_until)
        for dsn in ("", "host=external.example user=a dbname=b",
                    "host=127.0.0.1 hostaddr=10.0.0.1 user=a dbname=b",
                    "service=staging host=127.0.0.1 user=a dbname=b"):
            code, out, err, insert = self.call(json.dumps(item).encode(), dsn)
            self.assertEqual((code, out), (2, ""))
            insert.assert_not_called()

    def test_validate_only_without_database_or_private_echo(self):
        """Preflight validates the same bytes as submission, without a connection."""
        out, err = io.StringIO(), io.StringIO()
        payload = json.dumps(entry() | {"item_name": "PRIVATE-FIXTURE"}).encode()
        with patch("cidade360.register_price.insert_pending") as insert, patch(
                "cidade360.register_price.validate_local_dsn") as validate_dsn:
            self.assertEqual(run(io.BytesIO(payload), out, err, "",
                                 validate_only=True), 0)
            insert.assert_not_called()
            validate_dsn.assert_not_called()
        self.assertEqual(json.loads(out.getvalue()), {"valid": True})
        self.assertEqual(err.getvalue(), "")
        self.assertNotIn("PRIVATE-FIXTURE", out.getvalue())

    def test_cli_validate_and_help_without_database(self):
        env = os.environ | {"CIDADE360_PRICE_REGISTRATION_DSN": "",
                            "PYTHONPATH": os.pathsep.join(filter(None, (
                                str(Path(__file__).resolve().parents[1] / "src"),
                                os.environ.get("PYTHONPATH"))))}
        command = [sys.executable, "-m", "cidade360.register_price"]
        def invoke(arguments, payload):
            return subprocess.run(command + arguments, input=payload, capture_output=True,
                                  env=env, timeout=10)
        good = json.dumps(entry()).encode()
        result = invoke(["--validate"], good)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"valid": True})
        self.assertEqual(result.stderr, b"")
        result = invoke(["--validate"], json.dumps(entry() | {"amount": "PRIVATE-FIXTURE"}).encode())
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")
        self.assertNotIn(b"PRIVATE-FIXTURE", result.stderr)
        result = invoke(["--help"], b"")
        self.assertEqual(result.returncode, 0)
        self.assertIn(b"--validate", result.stdout)
        result = invoke(["--invalid-option"], good)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"--invalid-option", result.stderr)
        result = invoke(["--validate", "--apply"], good)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")

    def test_cli_argument_modes_dispatch_before_reading_input(self):
        with patch("cidade360.register_price.run", return_value=0) as invoke:
            for args, preview in (([], False), (["--apply"], False), (["--validate"], True)):
                with self.subTest(args=args), patch.object(sys, "argv", ["register_price", *args]):
                    invoke.reset_mock()
                    self.assertEqual(main(), 0)
                    invoke.assert_called_once()
                    self.assertIs(invoke.call_args.kwargs["validate_only"], preview)
            for args in (["--unknown"], ["--val"], ["--validate", "--apply"]):
                with self.subTest(args=args), patch.object(sys, "argv", ["register_price", *args]), patch(
                        "sys.stderr", io.StringIO()):
                    invoke.reset_mock()
                    with self.assertRaises(SystemExit) as error:
                        main()
                    self.assertEqual(error.exception.code, 2)
                    invoke.assert_not_called()
