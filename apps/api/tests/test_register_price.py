import io
import json
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

from cidade360.register_price import run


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
